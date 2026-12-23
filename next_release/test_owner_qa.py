"""Local regression checks. No provider access or production data."""
import os,sqlite3,tempfile,unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
import company,storage,campaign,discovery,research,composer,recipient,workflow_bridge
from test_discovery import PLACE,ITEM

class OwnerQA(unittest.TestCase):
    def setUp(self):
        self.db=storage.connect(":memory:")
        self.addCleanup(self.db.close)
        self.cfg=dict(provider="Wikivoyage",automatic=True,category="Shopping",limit=3,
                      service="SEO",company="DigiBee",country="MY",city="Kuala Lumpur")
        self.row=dict(source="https://en.wikivoyage.org/wiki/KL#test",name="Sample Market",
                      website="",phone="",email="",address="1 Example Street",location="Kuala Lumpur, MY",
                      score=None,attribution="Fixture")

    def test_guide_only_repeats(self):
        first=storage.start(self.db,self.cfg)
        storage.save(self.db,first,self.row)
        extra=dict(self.row,name="Test Retail",source="https://example.org/2")
        with patch("voyage.discover",return_value=[dict(self.row)]),patch("enrichment.wikidata"),patch("pipeline.check"),patch("discovery.discover",return_value=[extra]) as maps:
            second=campaign.run(self.db,self.cfg)
            maps.assert_called_once()
            self.assertEqual(storage.rows(self.db,second)[0]["provider"],"OpenStreetMap")
            self.assertEqual(storage.rows(self.db,first),[self.row])

    def test_guide_keyword_filter(self):
        with patch("voyage.discover",return_value=[dict(self.row)]),patch("enrichment.wikidata"),patch("pipeline.check"),patch("discovery.discover",return_value=[]) as maps:
            campaign.run(self.db,dict(self.cfg,keywords="bakery"))
            self.assertEqual(maps.call_count,1)
            campaign.run(self.db,dict(self.cfg,keywords="market"))
            self.assertEqual(maps.call_count,1)

    def test_map_types(self):
        for label,accepted,excluded in [("shopping",{"shop":"books"},{"shop":"vacant"}),("accommodation",{"tourism":"guest_house"},{"tourism":"museum"})]:
            def row(tags):
                return discovery.osm_row(dict(ITEM,tags=dict(tags,name="Fixture")), "Soho","GB",label,PLACE)
            self.assertTrue(row(accepted))
            self.assertFalse(row(excluded))
            self.assertFalse(row({"amenity":"cafe"}))

    def test_separate_contact_sources(self):
        other=dict(self.row,source="https://example.org/3",address="29 Other Street",email="info@example.org")
        rows,stats=research.select(self.db,[dict(self.row),other],self.cfg)
        self.assertEqual(stats["duplicates"],1)
        self.assertFalse(rows[0].get("email"))

    def test_revised_message_reference(self):
        rid=storage.start(self.db,self.cfg)
        x=dict(self.row,campaign=rid,draft="Hello Sample Market",whatsapp_draft="Sample Market chat")
        storage.save(self.db,rid,x)
        for kind in ("Email","WhatsApp"):
            composer.save_edit(self.db,x,kind,"Sample Market edited "+kind,0)
        code,body=workflow_bridge.preview(self.db,dict(stage="drafts",request_id="review-edits",campaign_id=rid,prospect_id=recipient.key(x)))
        self.assertEqual(code,200)
        self.assertEqual(body["result"]["messages"],[recipient.message_id(x,k,"Sample Market edited "+k) for k in ("Email","WhatsApp")])

    def test_settings_and_form_isolation(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp,patch.dict(os.environ,DIGIBEE_DB=tmp+"/fixture.db"),patch("requests.sessions.Session.request",side_effect=AssertionError) as req:
            app=AppTest.from_file("app.py",default_timeout=45).run()
            def field(kind,title):
                return next(w for w in getattr(app,kind) if w.label.startswith(title))
            def submit(label):
                field("button",label).click().run()
                self.assertFalse(app.exception)
            submit("Settings")
            field("text_input","Tagline").set_value("Rejected tagline")
            field("text_area","Official websites").set_value("invalid")
            submit("Save company profile")
            self.assertTrue(app.error)
            submit("Save branding")
            db=storage.connect(os.environ["DIGIBEE_DB"])
            try:
                self.assertFalse(company.load(db,"DigiBee").get("tagline"))
                field("text_area","Official websites").set_value("https://example.org")
                field("text_input","Tagline").set_value("Fixture only")
                submit("Save company profile")
                field("text_area","Custom services").set_value("Example offer\nExample offer")
                submit("Save services")
                field("text_area","Frequently asked questions").set_value("Local FAQ")
                submit("Save knowledge base")
                field("text_area","Email signature").set_value("Example Team")
                submit("Save writing preferences")
                field("number_input","Minimum employees").set_value(15)
                field("number_input","Maximum employees").set_value(5)
                submit("Save preferences")
                self.assertTrue(app.error)
                field("number_input","Maximum employees").set_value(25)
                submit("Save preferences")
                b=company.load(db,"DigiBee")
                self.assertEqual([b[k] for k in ("tagline","faq","signature","max_size")],["Fixture only","Local FAQ","Example Team",25])
                submit("AI Agent")
                self.assertEqual(sum("Example offer" in v for v in app.multiselect[0].options),1)
                self.assertFalse(req.called)
            finally:
                db.close()

    def test_legacy_retry(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp,patch.dict(os.environ,DIGIBEE_DB=tmp+"/fixture.db"):
            db=storage.connect(os.environ["DIGIBEE_DB"])
            c=dict(self.cfg)
            del c["automatic"]
            rid=storage.start(db,c)
            storage.record(db,rid,"","No matches")
            db.close()
            app=AppTest.from_file("app.py",default_timeout=40).run()
            def click(label):
                next(w for w in app.button if w.label==label).click().run()
                self.assertFalse(app.exception)
            click("Campaigns & Leads")
            self.assertTrue(app.checkbox(key=f"maps_retry_{rid}").value)
            with patch("voyage.discover",return_value=[]),patch("enrichment.wikidata"),patch("discovery.discover",return_value=[]) as maps:
                click("Retry discovery")
                self.assertEqual(maps.call_count,1)
            with sqlite3.connect(os.environ["DIGIBEE_DB"]) as db:
                self.assertEqual(db.execute("SELECT count(*) FROM runs").fetchone()[0],2)

    def test_dashboard_shortcuts(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp,patch.dict(os.environ,DIGIBEE_DB=tmp+"/fixture.db"),patch("requests.sessions.Session.request",side_effect=AssertionError) as req:
            app=AppTest.from_file("app.py",default_timeout=40).run()
            for label,page in [("New campaign","AI Agent"),("Review leads","Leads"),("View drafts","Inbox")]:
                next(w for w in app.button if w.label==label).click().run()
                self.assertEqual(app.session_state["page"],page)
                self.assertFalse(app.exception)
                next(w for w in app.button if w.label=="Dashboard").click().run()
            self.assertFalse(req.called)

    def test_mixed_campaign_scope(self):
        from business_files import entry
        import presentation
        for i in range(2):
            rid=storage.start(self.db,dict(self.cfg,company=f"Profile {i}"))
            storage.save(self.db,rid,dict(self.row,draft="Hello Sample Market",whatsapp_draft="Sample Market chat"))
        runs=presentation.load(self.db)
        a,b=(runs[i]["leads"][0] for i in (1,2))
        self.assertNotEqual(recipient.key(a),recipient.key(b))
        self.assertEqual(len(list(research.distinct([a,b]))),1)
        for kind in ("Email","WhatsApp"):
            composer.save_edit(self.db,a,kind,"Sample Market revised "+kind,0)
            self.assertEqual(composer.saved(self.db,b,kind),("",0))
        self.assertEqual(entry(b,runs[2])["Company profile"],"Profile 1")
        with self.assertRaises(ValueError):
            entry(a,runs[2])
