import io,unittest,copy,json,sqlite3
from unittest.mock import patch
from pathlib import Path
from bs4 import BeautifulSoup
import storage,composer,email_design as design,email_import,email_review as review,drafts,attachments

class Studio(unittest.TestCase):
    def setUp(self):
        self.db=db=storage.connect(":memory:")
        self.addCleanup(db.close)
        self.c=dict(company="DigiBee",service="SEO",offers=["SEO"],category="Retail",city="London",country="GB",provider="Manual",limit=2)
        run=storage.start(db,self.c)
        self.x=dict(campaign=run,source="https://orchard.example",name="Orchard",identity_verified=True,qualified=True,
            email="team@orchard.example",verification={"email":"Business site"},sources={"email":"https://orchard.example"},
            draft="Subject: A question\n\nHello Orchard",sales_evidence={"SEO":["No text H1"]})
        storage.save(db,run,self.x)
        self.d=design.starter(self.c,self.x,"For {business}","Hello Orchard")

    def test_presets_and_facts(self):
        for name in design.PRESETS:
            d=design.starter(self.c,self.x,"Question","Hello Orchard",name)
            subject,body,html=design.render(d,self.x,self.c)
            self.assertIn("Orchard",body)
            self.assertIn("Orchard",html)
            self.assertEqual(d["template"],name)
        with self.assertRaises(ValueError):
            design.render(design.starter(self.c,self.x,"Review","Hello Orchard",design.PRESETS[2]),dict(self.x,identity_verified=False),self.c)

    def test_safe_import(self):
        payload='<script>alert(1)</script><style>@import "https://tracker"</style><iframe src="file:///secret"></iframe><img src="https://tracker"><p onclick="x()">Hello <strong>Orchard</strong> <a href="java&#x73;cript:alert(1)">Do not click</a></p><p><a href="https://example.org">Visit</a></p>'
        self.d["blocks"]=email_import.read(payload)
        _,body,html=design.render(self.d,self.x,self.c)
        self.assertIn("<strong>Orchard</strong>",html)
        self.assertIn("Visit (https://example.org)",body)
        for invalid in ("script","onclick","tracker","alert(1)","iframe","file:///"):
            self.assertNotIn(invalid,html)
        for url in ("javascript:void(1)","//bad","data:text/html,x","https://a@b","https://a/%0a","mailto:a@b.org?bcc=x"):
            with self.assertRaises(ValueError):
                design.link(url)
        with self.assertRaises(ValueError):
            email_import.read("<svg><script>bad</script></svg>")

    def test_escaping_and_images(self):
        self.d["blocks"].extend([design.block("Banner","Business banner",image=design.picture(Path("digibee-logo.png").read_bytes())),
            design.block("Columns","Left",right="<script>right</script>"),design.block("Bullets","One\nTwo"),
            design.block("Button","Talk to us",link="https://example.org")])
        _,body,html=design.render(self.d,self.x,self.c)
        self.assertIn("data:image/png",html)
        self.assertIn("• One\n• Two",body)
        self.assertIn("Talk to us — https://example.org",body)
        self.assertNotIn("<script>",html)
        self.assertIn("<li>Two</li>",html)
        with self.assertRaises(ValueError):
            design.picture(b"<svg/>")
        self.d["primary"]='"><script>'
        with self.assertRaises(ValueError):
            design.render(self.d,self.x,self.c)

    def test_template_lifecycle(self):
        d=design.reusable(self.d,self.x,self.c)
        db=self.db
        key=design.store_template(db,"DigiBee","Intro",d)
        prior=design.templates(db,"DigiBee")[key]
        self.assertEqual(design.templates(db,"Other"),{})
        self.assertNotIn("Orchard",prior["design"])
        new=design.apply_template(prior["design"],"Hello Willow","Intro")
        other=dict(self.x,name="Willow")
        subject,body,html=design.render(new,other,self.c)
        self.assertNotIn("Orchard",html)
        self.assertIn("Hello Willow",body)
        self.assertEqual(subject,"For Willow")
        design.store_template(db,"DigiBee","Renamed",d,prior)
        with self.assertRaises(ValueError):
            design.store_template(db,"DigiBee","Stale",d,prior)
        design.store_template(db,"DigiBee","Duplicate",d)
        self.assertEqual(len(design.templates(db,"DigiBee")),2)
        self.d["blocks"].append(design.block("Contact",self.x["email"]))
        with self.assertRaises(ValueError):
            design.reusable(self.d,self.x,self.c)

    def test_design_revision(self):
        db,x,d=self.db,self.x,self.d
        subject,body,html=design.render(d,x,self.c)
        text="Subject: "+subject+"\n\n"+body
        composer.save_edit(db,x,"Email",text,0,d)
        self.assertEqual(design.load(db,x,1),d)
        self.assertIsNone(design.load(db,dict(x,campaign=2),1))
        self.assertIsNone(design.load(db,dict(x,draft="A different draft"),1))
        revision=review.package(x,subject,body,html,{})[1]
        review.approve(db,"DigiBee",x,revision)
        d["background"]="#eeaaaa"
        composer.save_edit(db,x,"Email",text,1,d)
        self.assertEqual(review.gate(db,"DigiBee",x,revision),"Review required")
        self.assertEqual(design.load(db,x,2),d)
        with self.assertRaises(ValueError):
            composer.save_edit(db,x,"Email",text,1,d)

    def test_replacement_rebuilds_plain_text_once(self):
        d=copy.deepcopy(self.d)
        main=next(row for row in d["blocks"] if row.get("main"))
        main["text"]="Replacement message for Orchard"
        d["message_override"]=True
        d["blocks"]=[row for row in d["blocks"] if row.get("main") or row["kind"] not in ("Footer","Service highlight","Signature")]
        d["blocks"].append(design.block("Signature","DigiBee"))

        subject,body,html=design.render(d,self.x,self.c)
        text=design.canonical_text(d,self.x,self.c)
        self.assertIn("Replacement message for Orchard",body)
        self.assertNotIn("Hello Orchard",body)
        self.assertNotIn("Clear headings",html)
        self.assertEqual(body.count("Replacement message for Orchard"),1)
        composer.save_edit(db=self.db,x=self.x,kind="Email",text=text,revision=0,design=d,c=self.c)
        saved,_=composer.saved(self.db,self.x,"Email")
        _,saved_body,_=design.render(design.load(self.db,self.x,1),self.x,self.c)
        self.assertEqual(saved_body.count("Replacement message"),1)
        self.assertEqual(saved,text)

    def test_section_prompt(self):
        with patch.object(drafts,"ready",return_value=True),patch.dict("os.environ",GEMINI_API_KEY="fixture"),patch.object(drafts.requests,"post") as call:
            call.return_value.json.return_value={"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":"Review the homepage?"}]}}]}
            self.assertTrue(drafts.revise_section("Shorten","Review the page","Orchard","DigiBee",design.fields(self.x,self.c)))
            payload=call.call_args.kwargs["json"]
            self.assertNotIn(self.x["email"],str(payload))
            self.assertNotIn("image/png",str(payload))
