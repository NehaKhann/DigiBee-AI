import io,unittest,zipfile
from pathlib import Path
from email import policy,message_from_bytes
from unittest.mock import patch
import openpyxl
import attachments as a,composer,drafts,email_review as mail,storage,materials

class Inbox(unittest.TestCase):
    def setUp(self):
        self.db=db=storage.connect(":memory:")
        self.addCleanup(db.close)
        self.c=dict(company="DigiBee",service="SEO",offers=["SEO"],category="Retail",city="London",country="GB",provider="Manual",limit=2)
        run=storage.start(db,self.c)
        def create(name):
            x=dict(campaign=run,source="https://"+name+".example",name=name,identity_verified=True,
                   qualified=True,email="team@"+name+".example",verification={"email":"Business site"},
                   sources={"email":"https://"+name+".example"},draft="Subject: Review\n\nHello "+name)
            storage.save(db,run,x)
            return x
        self.x,self.y=create("Orchard"),create("Willow")
        self.data=Path("digibee-logo.png").read_bytes()
        self.key=a.store(db,self.x,"DigiBee","Example.png",self.data)

    def test_isolation(self):
        self.assertFalse(a.selected(self.db,self.x,"DigiBee"))
        a.select(self.db,self.x,"DigiBee",self.key,True)
        self.assertEqual(a.selected(self.db,self.x,"DigiBee"),{"Example.png":self.data})
        self.assertFalse(a.items(self.db,self.y))
        for x,company in [(self.y,"DigiBee"),(self.x,"Other"),(dict(self.x,draft="Different"),"DigiBee")]:
            with self.assertRaises(ValueError):
                a.select(self.db,x,company,self.key,True)
        a.select(self.db,self.x,"DigiBee",self.key,False,remove=True)
        self.assertFalse(a.items(self.db,self.x))

    def test_approval(self):
        x,db=self.x,self.db
        mail.approve(db,"DigiBee",x,"abc")
        a.select(db,x,"DigiBee",self.key,True)
        self.assertEqual(mail.gate(db,"DigiBee",x,"abc"),"Review required")
        a.select(db,x,"DigiBee",self.key,False)
        self.assertEqual(mail.gate(db,"DigiBee",x,"abc"),"Review required")
        mail.approve(db,"DigiBee",x,"abc")
        composer.save_edit(db,x,"Email","Subject: A specific idea\n\nHello Orchard",0)
        self.assertEqual(mail.gate(db,"DigiBee",x,"abc"),"Review required")
        self.assertEqual(composer.saved(db,x,"Email")[1],1)
        self.assertEqual(composer.saved(db,self.y,"Email"),("",0))

    def test_package(self):
        a.select(self.db,self.x,"DigiBee",self.key,True)
        def package(files):
            return mail.package(self.x,"Hello","Hello Orchard","<p>Hello Orchard</p>",files,db=self.db,company_name="DigiBee")
        with self.assertRaises(ValueError):
            package({"Other.png":self.data})
        raw,rev=package({"Example.png":self.data})
        msg=message_from_bytes(raw,policy=policy.default)
        self.assertIsNone(msg["To"])
        self.assertEqual(next(msg.iter_attachments()).get_payload(decode=True),self.data)
        a.select(self.db,self.x,"DigiBee",self.key,False)
        self.assertNotEqual(rev,package({})[1])

    def test_upload_rules(self):
        for name,data in [("../a.png",self.data),("notes.pdf",self.data),("fake.docx",b"PK"),("x.exe",b"MZ"),("x.pdf",b"%PDF- /JavaScript %%EOF"),("x.jpg",b"x"*1000001)]:
            with self.assertRaises(ValueError):
                a.validate(name,data,1)
        out=io.BytesIO()
        openpyxl.Workbook().save(out)
        a.validate("Offer.xlsx",out.getvalue(),1)
        with self.assertRaises(ValueError):
            a.validate("Offer.pptx",out.getvalue(),1)
        a.validate("Review.pdf",materials.pdf(self.x,self.c,False),10)

    def test_company_document_copy(self):
        db,x=self.db,self.x
        pdf=materials.pdf(x,self.c,False)
        with db:
            db.execute("INSERT INTO knowledge_files VALUES(?,?,?)",("DigiBee","Guide.pdf",pdf))
        k=a.store(db,x,"DigiBee","Guide.pdf",pdf,"Company copy")
        self.assertEqual(a.selected(db,x,"DigiBee"),{})
        a.select(db,x,"DigiBee",k,True)
        self.assertEqual(a.selected(db,x,"DigiBee")["Guide.pdf"],pdf)
        a.select(db,x,"DigiBee",k,False,remove=True)
        self.assertEqual(db.execute("SELECT content FROM knowledge_files").fetchone()[0],pdf)

    def test_private_data_never_in_prompt(self):
        with patch.object(drafts,"ready",return_value=True),patch.dict("os.environ",GEMINI_API_KEY="fixture"),patch.object(drafts.requests,"post") as call:
            call.return_value.json.return_value={"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":"Which page matters most to Orchard?"}]}}]}
            self.assertTrue(drafts.document_intro("Orchard","DigiBee","SEO",[],"Clear headings",False))
            self.assertNotIn("Example.png",str(call.call_args))
            self.assertNotIn("knowledge_files",str(call.call_args))
