import os
import unittest
from datetime import datetime,timedelta,timezone
from unittest.mock import patch,Mock
import apify_actor
import firecrawl_client as fc
import pipeline
import storage
import providers
import company
import research


class FirecrawlTests(unittest.TestCase):
    def setUp(self):
        self.db=storage.connect(":memory:")
        self.addCleanup(self.db.close)
        for ctx in [patch.dict(os.environ,FIRECRAWL_API_KEY="fixture",FIRECRAWL_FREE_ONLY="true",
                               FIRECRAWL_DAILY_LIMIT="3",FIRECRAWL_CYCLE_LIMIT="5",FIRECRAWL_ALLOWED_DOMAINS=""),
                    patch.object(fc,"CACHE",{}),patch.object(pipeline,"CACHE",{}),patch.object(fc,"PAUSE",0)]:
            ctx.start()
            self.addCleanup(ctx.stop)
        t=datetime.now(timezone.utc)
        self.info=dict(data=dict(remainingCredits=1025,planCredits=1000,
                                 billingPeriodStart=(t-timedelta(days=1)).isoformat(),
                                 billingPeriodEnd=(t+timedelta(days=29)).isoformat()))

    def test_cache_budget_and_stop(self):
        page=dict(data=dict(html="<html>",metadata=dict(creditsUsed=1)))
        with patch.object(fc,"request",side_effect=[self.info,page,self.info,dict(data=dict(web=[],creditsUsed=2))]) as req:
            for _ in range(2):
                self.assertEqual(fc.call(self.db,site="https://example.org"),page)
            self.assertEqual(req.call_count,2)
            self.assertEqual(req.call_args.args[1]["proxy"],"basic")
            fc.call(self.db,query="Test cafe")
            for kwargs in [dict(test=True),dict(site="https://example.org/contact")]:
                with self.assertRaises(ValueError):
                    fc.call(self.db,**kwargs)
            self.assertEqual(req.call_count,4)
            self.assertEqual(fc.usage(self.db),(3,3,3,5))

    def test_credit_gate(self):
        for changes in [dict(planCredits=3000),dict(remainingCredits=0),dict(remainingCredits=1)]:
            with patch.object(fc,"request",return_value={"data":dict(self.info["data"],**changes)}) as req:
                with self.assertRaises(ValueError):
                    fc.call(self.db,query="Shop")
                self.assertEqual(req.call_count,1)

    def test_cooldown(self):
        with patch("requests.request",return_value=Mock(status_code=429,headers={})) as req,patch("time.sleep"):
            for _ in range(2):
                with self.assertRaises(ValueError):
                    fc.call(self.db,test=True)
            self.assertEqual(req.call_count,1)

    def test_pipeline(self):
        company.save(self.db,dict(company="Test",Firecrawl=True))
        c=dict(company="Test",offers=["Website development"],depth=3)
        site="https://example.org/"
        def local(url,*args,**kwargs):
            links=[site+"contact",site+"book"] if url==site else []
            return dict(audit="Checked",remote_allowed=True,final_url=url,technical_score=15,
                        _records=[({},"Example Dental Paris",links)])
        def remote(db,url,*args):
            if url.endswith("book"):
                raise ValueError("Budget reached")
            return ({"email":"team@example.org"} if url.endswith("contact") else {},"Example Dental Paris",[])
        x=dict(name="Example Dental",location="Paris, FR",website=site,provider="Apify",sources={})
        research.prepare(x)
        with patch("providers.enhanced",side_effect=remote) as calls:
            pipeline.check(self.db,c,x,local,lambda *_:None)
            self.assertEqual(calls.call_count,3)
        self.assertEqual(x["sources"]["email"],site+"contact")
        self.assertEqual(x["verification"]["email"],"Business site")
        self.assertEqual(x["technical_score"],15)
        self.assertFalse(x["qualified"])

    def test_robots_and_unmatched(self):
        company.save(self.db,dict(company="Test",Firecrawl=True))
        c=dict(company="Test",offers=["SEO"])
        x=dict(name="Example Dental",location="Paris, FR",website="https://example.org",provider="Apify",sources={})
        research.prepare(x)
        with patch("providers.enhanced") as calls:
            pipeline.check(self.db,c,x,Mock(return_value=dict(audit="Skipped per robots policy")),lambda *_:None)
            calls.assert_not_called()
        self.assertFalse(x["qualified"])

    def test_booking_evidence_separate_from_seo(self):
        html="<html><body>Example Dental Paris. Call to book an appointment. "+"Information "*30+"</body></html>"
        url="https://example.org/book"
        with patch("providers.call",return_value={"data":{"html":html,"metadata":{"url":url}}}):
            result=providers.enhanced(self.db,url,"Example Dental",["Booking systems","SEO"])
        workflows=result[0]["published_workflows"]
        self.assertTrue(workflows)
        self.assertEqual({r[0] for r in workflows},{"Booking systems"})

    def test_unconfirmed_domain_never_becomes_contact(self):
        company.save(self.db,dict(company="Test",Firecrawl=True))
        x=dict(name="Example Dental",location="Paris, FR",website="",provider="Apify",sources={})
        research.prepare(x)
        local=Mock(return_value=dict(audit="Checked",final_url="https://example.org/",
             _records=[({"email":"hello@example.org"},"Another business",[])]))
        with patch("providers.candidate",return_value="https://example.org/"):
            pipeline.check(self.db,dict(company="Test",offers=["SEO"],find_sites=True),x,local,lambda *_:None)
        self.assertFalse(x.get("email"))
        self.assertFalse(x.get("website"))
        self.assertFalse(x["qualified"])

    def test_matching_apify_input(self):
        now=datetime.now(timezone.utc).isoformat()
        entry=dict(status="SUCCEEDED",actId="own",buildId="match",startedAt=now,defaultKeyValueStoreId="kv")
        for country in [1,2]:
            with patch.object(apify_actor,"api",side_effect=[dict(items=[entry]),dict(bounds=[1,2,3,4],relation=country)]):
                args=(dict(actor="own",build="match"),dict(bounds=(1,2,3,4),relation=1))
                if country==1:
                    self.assertEqual(apify_actor.recent(*args),entry)
                else:
                    with self.assertRaises(ValueError):
                        apify_actor.recent(*args)
