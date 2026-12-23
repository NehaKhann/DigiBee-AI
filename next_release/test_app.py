import os
import tempfile
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

import audit
import storage
import discovery
import drafts
import campaign
from contacts import contacts
from bs4 import BeautifulSoup


class Tests(unittest.TestCase):
    def test_mobile_styles(self):
        with open("style.css","r",encoding="utf-8") as stylesheet:
            css=stylesheet.read()
        self.assertIn("@media(max-width:768px)",css)
        self.assertIn("grid-template-columns:repeat(2,minmax(0,1fr))",css)
        self.assertIn("font-size:16px",css)
        self.assertIn("overflow-x:auto",css)
        self.assertIn("justify-content:flex-start",css)

    def test_explicit_contacts(self):
        page = BeautifulSoup('<a href="tel:+123456789"></a><a href="https://wa.me.invalid/123456789"></a>',"html.parser")
        self.assertEqual(contacts(page),{"phone":"+123456789"})
        page.a["href"]="https://wa.me/123456789?text=ignored"
        self.assertEqual(contacts(page),{"whatsapp_link":"https://wa.me/123456789"})

    def test_both_retry(self):
        db=storage.connect(":memory:")
        config={"channel":"Both"}
        rid=storage.start(db,config)
        lead=dict(name="fixture",source="test",score=20,qualified=True)
        with patch("campaign.draft",side_effect=[("email","ok"),("","failed"),("short","ok")]) as request:
            campaign.generate(db,rid,config,lead)
            campaign.generate(db,rid,config,lead)
            self.assertEqual([c.args[-1] for c in request.call_args_list],["Email","WhatsApp","WhatsApp"])
        self.assertEqual(storage.rows(db,rid)[0]["whatsapp_draft"],"short")
        self.assertEqual(drafts.selected({}),["Email"])
        self.assertEqual(drafts.selected({"channel":"WhatsApp"}),["WhatsApp"])

    def test_checks(self):
        html = "<html><title>Test</title><body><h1>Test</h1>"+ "content "*40+"</body></html>"
        self.assertEqual(audit.inspect_html(html,"https://example.org")["score"],40)
        self.assertIsNone(audit.audit("http://127.0.0.1/")["score"])
        self.assertIsNone(audit.audit("")["score"])

    def test_dedup(self):
        row = dict(source="1",name="fixture",address="a",website="http://www.example.org")
        self.assertEqual(len(discovery.unique([row,dict(row,source="2",address="b",website="https://example.org")],2)),1)

    def test_csv(self):
        self.assertIn(b"'=1",storage.export([dict(name="=1")]))

    def test_missing_key(self):
        with patch.dict(os.environ,GEMINI_API_KEY=""):
            self.assertFalse(drafts.ready())

    def test_agent_drafts(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder, patch.dict(os.environ,DIGIBEE_DB=folder+"/test.db"), \
                patch("drafts.ready",return_value=True),patch("presentation.check_connection",return_value=True), \
                patch("campaign.audit",return_value=dict(score=45,audit="Checked",findings="No text H1",final_url="https://example.org",
                    evidence={"SEO":["No populated meta description","No text H1"]},
                    points={"No populated meta description":25,"No text H1":20},
                    _records=[({"signals":{"Supplier requests":"Seeking an SEO supplier"}},"Fixture Malacca",[])])), \
                patch("campaign.draft",side_effect=[("Email fixture","ok"),("Chat fixture","ok")]), \
                patch("discovery.discover",return_value=[dict(name="fixture",source="test",website="https://example.org",
                    location="Malacca, MY",address="test",phone="",email="",attribution="test")]):
            app=AppTest.from_file("app.py",default_timeout=45).run()
            def click(label):
                next(b for b in app.button if b.label==label).click().run()
                self.assertFalse(app.exception)
            click("AI Agent")
            app.selectbox(key="place_choice").select("Malacca, Melaka").run()
            next(w for w in app.selectbox if w.label=="Industry").select("Dentist")
            app.radio[0].set_value("Both")
            next(w for w in app.checkbox if w.label=="Prepare AI drafts for qualified leads").check()
            click("Start campaign")
            self.assertEqual(app.metric[3].value,"2")
            click("Review drafts")
            self.assertEqual([t.label for t in app.tabs[:2]],["Email","WhatsApp"])

    def test_retry_keeps_history(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder, patch.dict(os.environ,DIGIBEE_DB=folder+"/test.db",GEMINI_API_KEY=""):
            db=storage.connect(os.environ["DIGIBEE_DB"])
            cfg=dict(storage.DEFAULT,category="Restaurant",city="Soho, London",country="GB",
                     service="SEO",limit=5,provider="OpenStreetMap")
            original=storage.start(db,cfg)
            storage.record(db,original,"Overpass HTTP 502","Failed")
            app=AppTest.from_file("app.py",default_timeout=45).run()
            next(b for b in app.button if b.label=="Campaigns & Leads").click().run()
            with patch("discovery.discover",return_value=[dict(name="fixture",source="test",website="",address="test",phone="",email="",attribution="test")]) as search:
                next(b for b in app.button if b.label=="Retry discovery").click().run()
                self.assertEqual(search.call_args.args,("GB","Soho, London","Restaurant",5))
            self.assertFalse(app.exception)
            self.assertEqual([r[0] for r in db.execute("SELECT status FROM runs ORDER BY id")],["Failed","Saved"])
            db.close()

    def test_ui(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder, patch.dict(os.environ,DIGIBEE_DB=folder+"/test.db",GEMINI_API_KEY=""):
            app = AppTest.from_file("app.py",default_timeout=45).run()
            def click(label):
                next(b for b in app.button if b.label==label).click().run()
                self.assertFalse(app.exception)
            click("New campaign")
            app.selectbox(key="place_choice").select("Malacca, Melaka").run()
            with patch("voyage.discover",return_value=[dict(name="fixture",source="test",website="",address="test",phone="",email="",attribution="test")]):
                click("Start campaign")
            self.assertFalse(app.exception)
            self.assertEqual(app.metric[0].value,"1")
            self.assertEqual(app.metric[1].value,"0")
            self.assertCountEqual([b.label for b in app.get("download_button")],
                ["Campaign CSV","Excel","Column guide"])
            click("Review leads")
            self.assertCountEqual([b.label for b in app.get("download_button")],["Simple CSV","Evidence CSV","Excel","Column guide"])
            app.text_input[0].set_value("missing").run()
            self.assertFalse(app.exception)
            for page in ("Inbox","Reports","Settings","Dashboard"):
                click(page)
