import io,json,os,unittest,tempfile,threading
from unittest.mock import patch
from pathlib import Path
from email import message_from_bytes,policy
from http.client import HTTPConnection
import openpyxl
import business_files as files
import email_review as mail
import storage,recipient,presentation,providers,site_match,workflow_bridge as bridge,firecrawl_client as fc,maintenance

class Release(unittest.TestCase):
    def test_email_test_reservation_limit_and_confirm(self):
        data=dict(test_mode=True,request_id="email-test-001",sender="n.nehakhan333@gmail.com",
                  test_recipient="n.nehakhan333@gmail.com",subject="DigiBee test",body="This is a DigiBee automation test.",
                  daily_limit=2)
        code,result=bridge.email_test(self.db,data)
        self.assertEqual(code,200)
        self.assertEqual(result["status"],"reserved")
        code,result=bridge.email_test_confirm(self.db,dict(request_id="email-test-001"))
        self.assertEqual(code,200)
        self.assertEqual(result["status"],"sent")
        code,_=bridge.email_test(self.db,dict(data,request_id="email-test-002"))
        self.assertEqual(code,200)
        code,_=bridge.email_test_confirm(self.db,dict(request_id="email-test-002"))
        self.assertEqual(code,200)
        code,_=bridge.email_test(self.db,dict(data,request_id="email-test-003"))
        self.assertEqual(code,429)

    def test_delete_campaign_backup_and_isolation(self):
        self.db.close()
        import tempfile,sqlite3
        with tempfile.TemporaryDirectory() as folder:
            db=storage.connect(folder+"/campaign.db")
            rid=storage.start(db,dict(company="Test"))
            storage.save(db,rid,dict(name="Test Store",source="https://example.org",score=None))
            storage.record(db,rid,"Test log","Saved")
            with self.assertRaises(ValueError):
                maintenance.delete_campaign(db,rid,"wrong")
            backup=maintenance.delete_campaign(db,rid,"DELETE CAMPAIGN "+str(rid))
            self.assertTrue(backup.is_file())
            self.assertFalse(db.execute("SELECT 1 FROM runs WHERE id=?",(rid,)).fetchone())
            db.close()

    def test_n8n_workflows_are_inactive_and_credentialed(self):
        for path in sorted(Path("workflows").glob("*.json")):
            workflow=json.loads(path.read_text())
            self.assertFalse(workflow.get("active",False))
            http_nodes=[node for node in workflow["nodes"] if node["type"]=="n8n-nodes-base.httpRequest"]
            self.assertTrue(http_nodes)
            for node in http_nodes:
                self.assertEqual(node["credentials"]["httpHeaderAuth"]["name"],"DigiBee local bridge")

    def setUp(self):
        self.db=storage.connect(":memory:")
        self.addCleanup(self.db.close)
        self.config=dict(company="Test",category="Retail",country="GB",city="London",service="SEO",provider="Manual",limit=1,knowledge="confidential")
        run=storage.start(self.db,self.config)
        self.row=dict(campaign=run,name="Example Store",source="https://example.org/?token=secret",
            website="https://example.org",location="London, GB",phone="+442000000000",email="info@example.org",
            address="10 Example Road",identity_verified=True,qualified=True,score=50,sales_score=70,
            verification={"email":"Business site"},sources={"email":"https://example.org/contact"})
        storage.save(self.db,run,self.row)

    def test_downloads(self):
        x=self.row
        r=presentation.load(self.db)[1]
        row=files.entry(x,r)
        self.assertEqual(row["Lead ID"],recipient.key(x))
        self.assertEqual(row["Qualification"],"Qualified")
        self.assertEqual(files.mailbox(dict(x,email="person@example.org")),"Withheld")
        self.assertEqual(files.campaign_row(r)["Qualified"],1)
        self.assertNotIn("confidential",str(row))
        self.assertNotIn("secret",str(row))
        with self.assertRaises(ValueError):
            files.entry(x,dict(r,id=2))
        for s in ("=1+1"," \t-2","@test","+42011111111","001234","＝2"):
            self.assertTrue(files.safe(s).startswith("'"))
        row["Business name"]="=HYPERLINK(1)"
        row["Address"]="東京 · Zürich"
        raw=files.csv_file([row])
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
        self.assertIn("東京",raw.decode("utf-8-sig"))
        book=openpyxl.load_workbook(io.BytesIO(files.workbook([row])))
        self.assertEqual(book["Column guide"].max_row,len(row)+1)
        cells=list(book.active.rows)[1]
        self.assertFalse(any(c.data_type=="f" for c in cells))
        self.assertEqual(cells[list(row).index("Business phone")].value,x["phone"])

    def test_local_and_search(self):
        row=dict(self.row,website="",attribution="Test")
        self.assertTrue(site_match.known(self.db,row))
        self.assertFalse(site_match.known(self.db,dict(row,source="different",location="Leeds, GB")))
        self.assertFalse(site_match.match(row,"Example Store London",{"phone":"1234567890"}))
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"places"
            meta=dict(names={"primary":"Example"},addresses=[dict(country="GB",locality="London",freeform=row["address"])],websites=["https://example.org"])
            path.write_text(json.dumps(dict(id="test",properties=meta)))
            other=dict(row,location="Leeds, GB")
            site_match.supplement([row,other],path)
            self.assertEqual(row["website"],"https://example.org")
            self.assertFalse(other["website"])
        with patch.dict(os.environ,FIRECRAWL_ALLOWED_DOMAINS=""),patch.object(fc,"call",return_value={"data":{"web":[
              dict(title="Example London",url="https://yelp.com/example"),dict(title="Example London",url="https://example.org")]}}) as request:
            for _ in range(2):
                self.assertEqual(providers.candidate(self.db,row),"https://example.org")
            request.assert_called_once()

    def test_budget(self):
        with patch.dict(os.environ,FIRECRAWL_DAILY_LIMIT="10",FIRECRAWL_CYCLE_LIMIT="50"):
            self.assertEqual(fc.limits(self.db),(10,50))
        with self.assertRaises(ValueError):
            fc.set_limits(self.db,51,500)
        fc.set_limits(self.db,1,10)
        with patch.object(fc,"enabled",return_value=True),patch.object(fc,"balance"),patch.object(fc,"request",return_value={"data":{},"creditsUsed":1}) as request,patch.dict(os.environ,FIRECRAWL_API_KEY="fixture"),patch.object(fc,"CACHE",{}):
            with fc.attributed(1):
                fc.call(self.db,site="https://example.org/")
            self.assertEqual(tuple(self.db.execute("SELECT * FROM campaign_receipts").fetchone()),(1,"scrape",1))
            with self.assertRaises(ValueError):
                fc.call(self.db,site="https://other.example/")
            request.assert_called_once()

    def test_review(self):
        x=self.row
        prefix="campaign-1-"+recipient.key(x)[:12]
        raw,revision=mail.package(x,"Review",x["name"],"<p>Example Store</p>",{prefix+s:b"%PDF" for s in ["-review.pdf","-brochure.pdf"]})
        message=message_from_bytes(raw,policy=policy.default)
        self.assertIsNone(message["To"])
        self.assertEqual(len(list(message.iter_attachments())),2)
        with self.assertRaises(ValueError):
            mail.approve(self.db,"Other",x,revision)
        mail.approve(self.db,"Test",x,revision)
        with patch.object(mail.company,"load",return_value=dict(limit=0)):
            self.assertIn("Daily limit",mail.gate(self.db,"Test",x,revision))
        with self.db:
            self.db.execute("INSERT INTO mail_outbox(company,run,address,revision) VALUES('Test',1,?,?)",(x['email'],revision))
        self.assertEqual(mail.gate(self.db,"Test",x,revision),"Duplicate blocked")
        mail.suppress(self.db,"Test",x["email"])
        self.assertEqual(mail.gate(self.db,"Test",x,revision),"Opted out")

    def test_workflows(self):
        paths=list(Path("workflows").glob("*.json"))
        self.assertEqual(len(paths),13)
        for path in paths:
            job=json.loads(path.read_text(encoding="utf8"))
            self.assertFalse(job["active"])
            for node in job["nodes"]:
                if node["type"]=="n8n-nodes-base.httpRequest":
                    credential=node["credentials"]["httpHeaderAuth"]
                    self.assertEqual(credential["name"],"DigiBee local bridge")
                if "schedule" in node["type"].lower():
                    self.assertTrue(node["disabled"])
        data=dict(stage="qualification",request_id="ticket-0001",campaign_id=1,prospect_id=recipient.key(self.row))
        first=bridge.preview(self.db,data)
        self.assertEqual(first[1]["status"],"previewed")
        self.assertEqual(first,bridge.preview(self.db,data))
        self.assertEqual(bridge.preview(self.db,dict(data,stage="research"))[0],409)
        for stage in bridge.PLANNED:
            self.assertEqual(bridge.preview(self.db,dict(data,stage=stage))[1]["status"],"blocked")

    def test_loopback(self):
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,DIGIBEE_DB=tmp+"/test.db"),bridge.ThreadingHTTPServer(("127.0.0.1",0),bridge.Bridge) as server:
            clone=storage.connect(os.environ["DIGIBEE_DB"])
            self.db.backup(clone)
            clone.close()
            server.auth=b"Bearer fixture"
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                for endpoint,auth,code in [("preview","",401),("preview","Bearer fixture",200),("status","Bearer fixture",200)]:
                    client=HTTPConnection(*server.server_address,timeout=4)
                    client.request("POST","/v1/"+endpoint,json.dumps(dict(request_id="example-01",stage="campaign",campaign_id=1)),{"Authorization":auth})
                    res=client.getresponse()
                    self.assertEqual(res.status,code)
                    if code==200:
                        self.assertEqual(json.loads(res.read())["status"],"previewed")
                    client.close()
            finally:
                server.shutdown()
                thread.join()
