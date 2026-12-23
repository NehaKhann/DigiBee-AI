import os
import tempfile
import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest

import materials
import recipient
import research
import storage


class RecipientTests(unittest.TestCase):
    def test_documents(self):
        x=dict(name="Osteria Gamberoni",website="https://example.org",identity_verified=True,
               sales_evidence={"SEO":["No text H1"]},sales_score=67)
        c=dict(company="DigiBee",offers=["SEO"],service="SEO")
        with self.assertRaises(ValueError):
            materials.email(x,c,"For Ciccio","Hello Ciccio")
        html=materials.email(x,c,"Osteria Gamberoni","<script>invalid</script>")
        self.assertNotIn("<script>",html)
        for report in [True,False]:
            data=materials.pdf(x,c,report)
            self.assertEqual(len(materials.previews(data)),1)
            doc=materials.pdfium.PdfDocument(data)
            page=doc[0]
            text=page.get_textpage().get_text_bounded()
            self.assertIn(x["name"],text)
            self.assertNotIn("Ciccio",text)
            self.assertNotIn("67/100",text)
            doc.close()

    def test_channels(self):
        for email,wa,phone in [(1,0,0),(0,0,1),(0,1,0),(1,1,1),(0,0,0)]:
            x=dict(qualified=True,identity_verified=True,channel="Both",
                   email="team@company.example" if email else "",phone="12345678" if phone else "",
                   whatsapp_link="https://wa.me/12345678" if wa else "",
                   verification=dict(email="Business site",whatsapp_link="Business site"),
                   sources=dict(email="https://company.example",whatsapp_link="https://company.example"))
            ready=recipient.readiness(x)
            self.assertTrue(research.qualifies(x))
            self.assertEqual(ready["email_ready"],bool(email))
            self.assertEqual(ready["whatsapp"],bool(wa))
            self.assertFalse(ready["whatsapp_ready"])
            self.assertEqual(ready["needs"],not(email and wa))
            x["verification"]["email"]="Public listing"
            self.assertFalse(recipient.readiness(x)["email_ready"])

    def test_minor_issue(self):
        x=dict(qualified=True,need_points={"No text H1":20},sales_score=67)
        self.assertFalse(research.qualifies(x))
        self.assertEqual(x["sales_score"],67)
        x["need_points"]["No populated meta description"]=25
        self.assertFalse(research.qualifies(x))
        x["need_points"]["Published supplier request"]=35
        self.assertTrue(research.qualifies(x))

    def test_navigation(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder,patch.dict(os.environ,DIGIBEE_DB=folder+"/test.db",GEMINI_API_KEY=""):
            db=storage.connect(os.environ["DIGIBEE_DB"])
            ids=[]
            for name in ["Ciccio","Osteria Gamberoni","The Hungry Tapir"]:
                cfg=dict(storage.DEFAULT,channel="Both",offers=["SEO"],service="SEO",category="Restaurant",city="KL",country="MY",provider="OpenStreetMap",limit=1)
                rid=storage.start(db,cfg)
                lead=dict(name=name,source="https://same.example",score=None,website="",address="",location="KL",
                          phone="",email="",audit="Unchecked",attribution="test",qualified=True,
                          draft="Subject: Hello "+name+"\n\nFor "+name,whatsapp_draft="For "+name)
                storage.save(db,rid,lead)
                row=dict(lead,campaign=rid)
                ids.append(recipient.key(row))
                self.assertTrue(recipient.bound(db,row))
                self.assertFalse(recipient.bound(db,dict(row,draft="wrong")))
                self.assertFalse(recipient.can_queue(db,row,"Email",row["draft"]))
            db.close()
            app=AppTest.from_file("app.py",default_timeout=30).run()
            def click(label):
                next(b for b in app.button if b.label==label).click().run()
                self.assertFalse(app.exception)
            def select(i):
                selectbox=next(b for b in app.selectbox if b.label.startswith("Select a business"))
                self.assertEqual(len(selectbox.options),3)
                selectbox.select(ids[i]).run()
                self.assertFalse(app.exception)
                self.assertEqual(app.session_state["selection"],ids[i])
            def subject():
                return next(b for b in app.text_input if b.label=="Subject")
            click("Campaigns & Leads")
            click("All Leads")
            select(0)
            select(1)
            click("Open Lead Details")
            self.assertEqual(app.session_state["selection"],ids[1])
            click("Open in Inbox")
            self.assertIn("Osteria",subject().value)
            click("Inbox")
            scope=next(i for i in app.selectbox if i.label=="Campaign")
            self.assertEqual(len(next(i for i in app.selectbox if i.label.startswith("Select a business")).options),1)
            scope.select(None).run()
            select(1)
            subject().set_value("Edited for Osteria Gamberoni").run()
            select(0)
            self.assertIn("Ciccio",subject().value)
            select(1)
            self.assertEqual(subject().value,"Edited for Osteria Gamberoni")
            next(i for i in app.text_input if i.label=="Search").set_value("Ciccio").run()
            self.assertFalse(any(b.label=="Subject" for b in app.text_input))
            next(i for i in app.text_input if i.label=="Search").set_value("").run()
            self.assertIn("Osteria",subject().value)
            next(i for i in app.selectbox if i.label=="Show").select("With email").run()
            self.assertFalse(any(b.label=="Subject" for b in app.text_input))
            next(i for i in app.selectbox if i.label=="Show").select("All").run()
            select(2)
            self.assertIn("Tapir",subject().value)
