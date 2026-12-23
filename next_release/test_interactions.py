import unittest
from unittest.mock import patch
import research,review,activity,business_tables,business_files
import recipient,storage,pipeline

class InteractionTests(unittest.TestCase):
    def test_minor_not_sales_need(self):
        weights={"No text H1":20,"No populated meta description":25,"No populated title":25}
        row=dict(provider="Apify",audit="Checked",identity_verified=True,evidence={"SEO":list(weights)},points=weights,
                 email="info@example.org",phone="+12025550123",verification={"email":"Business site","phone":"Business site"})
        research.assess(row,dict(offers=["SEO"],icp={"threshold":50}))
        self.assertEqual(row["need"],15)
        self.assertEqual(row["sales_score"],65)
        self.assertFalse(research.qualifies(row))
        historical=dict(row,need=40,sales_score=90,qualified=True)
        self.assertFalse(research.qualifies(historical))
        self.assertEqual(historical["sales_score"],90)
        row["signals"]={"Supplier requests":"Seeking an SEO partner"}
        research.assess(row,dict(offers=["SEO"]))
        self.assertTrue(research.qualifies(row))

    def test_observations(self):
        quote="Seeking an SEO supplier"
        x=dict(evidence={"SEO":["No text H1"],"Web design":["No text H1"]},
               sales_evidence={"SEO":[quote,"No text H1"]},signals={"Supplier requests":quote},
               sources={"Supplier requests":"https://example.org/request"},final_url="https://example.org")
        rows=list(review.observations(x))
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0][2],x["sources"]["Supplier requests"])
        self.assertEqual(rows[1][1],["SEO","Web design"])
        self.assertEqual(rows[1][2],x["final_url"])

    def test_channel_independence(self):
        x=dict(identity_verified=True,email="info@example.org",phone="+12025550123",
               sources={"email":"https://example.org"},verification={"email":"Business site"},qualified=True)
        self.assertIn("Email verified",review.channel_status(x,"Email"))
        self.assertIn("WhatsApp contact missing",review.channel_status(x,"WhatsApp"))
        x["whatsapp_link"]="https://wa.me/12025550123"
        self.assertIn("verification needed",review.channel_status(x,"WhatsApp"))
        x["sources"]["whatsapp_link"]="https://example.org"
        x["verification"]["whatsapp_link"]="Business site"
        self.assertIn("consent required",review.channel_status(x,"WhatsApp"))
        self.assertFalse(recipient.readiness(x)["whatsapp_ready"])

    def test_simulation(self):
        run=dict(config=dict(provider="Apify",limit=5,simulated=True,research_stats=dict(candidates=3,duplicates=1,irrelevant=0)),
                 status="Saved",started="fixture",leads=[dict(name="Sample",audit="Checked")]*2,
                 log="Apify dataset read.\nResearch elapsed 2.1s\nContinuing locally within the research budget.")
        self.assertIn("2 of 5",activity.summary(run))
        self.assertIn("credit limit",activity.summary(run))
        for kind,title,detail in activity.events(run):
            self.assertNotEqual(kind,"ok")
            self.assertIn("Simulated",title)

    def test_display_not_export(self):
        data=[{"Business phone":"+12025550123","Qualification":"Qualified"}]
        with patch.object(business_tables,"st") as ui:
            a,b=ui.columns.return_value=(unittest.mock.Mock(),unittest.mock.Mock())
            a.text_input.return_value=""
            b.multiselect.return_value=[]
            ui.multiselect.return_value=["Business phone"]
            business_tables.grid(data,"test",True)
            self.assertEqual(ui.dataframe.call_args.args[0][0]["Business phone"],"+12025550123")
            self.assertIn(b"'+12025550123",business_files.csv_file(data))

    def test_branch_cache(self):
        db=storage.connect(":memory:")
        self.addCleanup(db.close)
        with patch.object(pipeline,"CACHE",{}),patch.object(pipeline,"enrichment") as enrich,patch.object(pipeline.research,"assess"):
            audit=unittest.mock.Mock(return_value={"audit":"Checked","_records":[({}, "text", [])]})
            for branch in ("North","South","North"):
                x=dict(name="Shop",website="https://example.org",source=branch,location="Test city",address=branch)
                pipeline.check(db,dict(company="Example",offers=["SEO"]),x,audit,lambda *_:None)
            self.assertEqual(audit.call_count,2)
