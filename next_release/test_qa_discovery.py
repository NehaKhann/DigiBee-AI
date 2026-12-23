import unittest
from contextlib import ExitStack
from unittest.mock import patch
import storage,qa_sources as qa,campaign,providers,research,discovery,voyage,enrichment,presentation,activity

class DiscoveryQA(unittest.TestCase):
    def setUp(self):
        self.db=storage.connect(":memory:")
        self.addCleanup(self.db.close)
        stack=ExitStack()
        self.addCleanup(stack.close)
        for obj,key,value in [(campaign,"fixture_session",qa.Session),(providers,"apify_enabled",lambda *_:True),
           (providers,"firecrawl_enabled",lambda *_:True),(providers,"listings",qa.apify),
           (providers,"enhanced",qa.enhanced),(providers.firecrawl_client,"available",qa.available),
           (discovery,"discover",qa.maps),(voyage,"discover",qa.guide),(campaign,"audit",qa.audit),
           (campaign,"draft",qa.write),(enrichment,"wikidata",lambda *_:None)]:
            stack.enter_context(patch.object(obj,key,value))
        self.net=stack.enter_context(patch("requests.sessions.Session.request",side_effect=AssertionError))
    def launch(self,source="Apify",remote=True,case=0):
        guide=source=="Wikivoyage"
        cfg=dict(company="DigiBee",country="MY",city="Malacca, Melaka" if guide else "Kuala Lumpur",
            category="Accommodation" if guide else "Restaurant",provider=source,automatic=source!="Apify",limit=5,
            channel="Both",depth=3,icp=dict(threshold=60,signals=["Website improvements"]),ai_requested=True,
            offers=["SEO"],service="SEO",simulated=True,qa_scenario=qa.SCENARIOS[case],supplement_maps=case==10,remote_research=remote)
        rid=campaign.run(self.db,cfg)
        for x in storage.rows(self.db,rid):
            campaign.generate(self.db,rid,cfg,x)
        self.assertFalse(self.net.called)
        return presentation.load(self.db)[rid]
    def test_replay_2_3_4_5(self):
        self.launch(case=11)
        for source,remote in [("Apify",True),("Apify",True),("OpenStreetMap",False),("Wikivoyage",False),("Apify",False),("OpenStreetMap",True)]:
            run=self.launch(source,remote)
            self.assertEqual(run["status"],"Saved",run["log"])
            self.assertEqual(len(run["leads"]),5)
            for x in run["leads"]:
                self.assertTrue(research.qualifies(x) and x["email"] and x["draft"] and x["whatsapp_draft"],run["log"])
                self.assertEqual(bool(x.get("firecrawl_pages")),remote)
    def test_partial(self):
        for case,n in [(1,2),(2,3),(10,2)]:
            run=self.launch(case=case)
            self.assertEqual(len(run["leads"]),n,run["log"])
            self.assertIn("partial",activity.summary(run))
            trace=run["config"]["research_stats"]["sources"]
            self.assertEqual(trace[0]["accepted"],n)
            if case==2:
                self.assertEqual([trace[0][k] for k in ["duplicates","invalid","excluded"]],[1,1,1])
            if case==10:
                self.assertIn("unavailable",trace[1]["outcome"])
    def test_outages(self):
        self.assertEqual(self.launch(case=5)["status"],"Failed")
        for case in (3,4,9):
            run=self.launch(case=case)
            self.assertEqual(len(run["leads"]),5)
            if case!=3:
                self.assertFalse(any(x.get("firecrawl_pages") for x in run["leads"]))
    def test_missing(self):
        self.assertTrue(all(not x.get("email") and not x.get("phone") for x in self.launch(case=6)["leads"]))
        self.assertFalse(any(research.qualifies(x) for x in self.launch(case=7)["leads"]))
        self.assertTrue(all(research.qualifies(x) and not x["draft"] for x in self.launch(case=8)["leads"]))
    def test_exception(self):
        with patch.object(discovery,"discover",side_effect=RuntimeError):
            run=self.launch("OpenStreetMap")
            self.assertIn("Application error",activity.failure(run))
    def test_live_simulation_guard(self):
        cfg=dict(company="DigiBee",country="MY",city="Kuala Lumpur",category="Restaurant",
                 provider="Apify",limit=5,service="SEO",offers=["SEO"],icp={"threshold":60},
                 channel="Both",simulated=True,qa_scenario="Normal discovery")
        with patch.object(campaign,"fixture_session",None):
            with self.assertRaises(ValueError):
                campaign.run(self.db,cfg)
    def test_time(self):
        self.assertTrue(activity.local_time(dict(config={},started="2026-12-23 18:00:00")).startswith("2026-12-24 02:00"))
