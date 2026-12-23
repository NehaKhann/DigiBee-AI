import json
import os
import unittest
from unittest.mock import Mock,patch
from datetime import date
import tempfile
from streamlit.testing.v1 import AppTest
import campaign
import company
import insights
import materials
import providers
import pipeline
import presentation
import recipient
import storage
import workflow_bridge


class Iteration(unittest.TestCase):
    def setUp(self):
        self.db=storage.connect(":memory:")
        self.c=dict(storage.DEFAULT,country="MY",city="Kuala Lumpur",category="Restaurant",service="SEO",
                    offers=["SEO"],provider="Apify",limit=2)
        self.row=dict(name="Test Garden",address="KL",location="Kuala Lumpur, MY",source="https://example.org/1",
                      score=None,email="",phone="",website="",attribution="Fixture",audit="Check pending")

    def tearDown(self):
        self.db.close()

    def test_apify(self):
        record=dict(title="Test Garden",city="Kuala Lumpur",countryCode="MY",categoryName="Restaurant",
                    url=self.row["source"],email="test.person@example.org",totalScore=3)
        with patch("providers.dataset",return_value="existing"),patch("providers.call",return_value=[record,dict(record,city="London"),dict(record,categoryName="Bar")]):
            result=providers.listings(self.db,self.c)
            self.assertEqual(len(result),1)
            self.assertFalse(result[0]["email"])
            self.assertEqual(result[0]["rating"],3)

    def test_firecrawl(self):
        html="<html><body>Garden Restaurant "+"content "*40+"<a href='mailto:info@example.org'>Contact</a></body></html>"
        with patch.dict(os.environ,FIRECRAWL_ALLOWED_DOMAINS="example.org"),patch("providers.call",return_value={"data":{"html":html}}) as call:
            self.assertIsNone(providers.enhanced(self.db,"https://other.example","Garden",["SEO"]))
            result=providers.enhanced(self.db,"https://example.org","Garden",["SEO"])
            self.assertEqual(result[0]["email"],"info@example.org")
            self.assertEqual(call.call_count,1)

    def test_budget(self):
        with patch.dict(os.environ,APIFY_DAILY_LIMIT="0"),patch("providers.configured",return_value=True),patch("providers.requests.get") as get:
            with self.assertRaises(ValueError):
                providers.call(self.db,"Apify")
            get.assert_not_called()

    def test_fallback(self):
        company.save(self.db,dict(company="DigiBee",Apify=True))
        with patch("providers.listings",side_effect=ValueError("quota")),patch("discovery.discover",return_value=[self.row]),patch("enrichment.wikidata"):
            rid=campaign.run(self.db,self.c)
            row=storage.rows(self.db,rid)[0]
            self.assertEqual(row["provider"],"OpenStreetMap")
            self.assertEqual(insights.bucket(row),"Research needed")

    def test_bridge_and_resume(self):
        rid=storage.start(self.db,self.c)
        storage.save(self.db,rid,self.row)
        event=dict(request_id="review-123",campaign_id=rid,stage="research",prospect_id=recipient.key(dict(self.row,campaign=rid)))
        self.assertEqual(workflow_bridge.register(self.db,event)[0],202)
        self.assertEqual(workflow_bridge.register(self.db,event)[0],409)
        self.assertEqual(workflow_bridge.register(self.db,dict(event,stage="email-send"))[0],403)
        run=presentation.load(self.db)[rid]
        with patch("enrichment.wikidata"):
            pipeline.retry(self.db,run,run["leads"],lambda *args:None)
        self.assertEqual(presentation.load(self.db)[rid]["status"],"Saved")
        self.assertEqual(self.db.execute("select count(*) from research_history").fetchone()[0],1)

    def test_counts(self):
        rows=[dict(self.row,campaign=1),dict(self.row,campaign=2),dict(self.row,name="Food stalls",campaign=2)]
        stats=insights.stats([dict(leads=rows)])
        self.assertEqual([stats[k] for k in ("Saved entries","Unique businesses","Excluded listings","Repeated entries","Unassessed")],[3,1,1,1,1])
        self.assertEqual(insights.rate(stats),"Unassessed")

    def test_brand(self):
        company.save(self.db,dict(company="Other",primary="#053214",phone="12345678"))
        b=company.load(self.db,"Other")
        self.assertNotEqual(b["phone"],company.load(self.db,"DigiBee")["phone"])
        c=dict(self.c,company="Other",brand=b)
        html=materials.email(self.row,c,"Test Garden","Hello")
        self.assertNotIn("DigiBee",html)
        self.assertIn("#053214",html)
        self.assertIn("12345678",html)
        self.assertIn(b"%PDF",materials.pdf(self.row,c,False,[("Performance","No sales events")]))

    def test_app(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as path,patch.dict(os.environ,DIGIBEE_DB=path+"/ui.db",GEMINI_API_KEY=""):
            db=storage.connect(os.environ["DIGIBEE_DB"])
            rid=storage.start(db,self.c)
            storage.save(db,rid,self.row)
            db.close()
            a=AppTest.from_file("app.py",default_timeout=40).run()
            for label in ["Reports","Inspect qualified","Settings","Campaigns & Leads"]:
                next(b for b in a.button if b.label==label).click().run()
                self.assertFalse(a.exception)
