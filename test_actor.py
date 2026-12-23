import os
from pathlib import Path
import unittest
from unittest.mock import patch
import apify_actor as actor
import providers
import storage


class PrivateActorTests(unittest.TestCase):
    def setUp(self):
        env=patch.dict(os.environ,APIFY_TOKEN="fixture",APIFY_FREE_ONLY="true",APIFY_DATASET_ID="",
                       APIFY_MONTHLY_BUDGET_USD="1",APIFY_DAILY_LIMIT="10")
        env.start()
        self.addCleanup(env.stop)
        self.db=storage.connect(":memory:")
        self.addCleanup(self.db.close)
        self.cfg=dict(category="Restaurant",country="MY",city="Kuala Lumpur",limit=3)
        self.place=dict(properties=dict(osm_type="R",osm_id=123,countrycode="MY",extent=[101,4,102,3]),
                        geometry=dict(coordinates=[101.5,3.5]))
        self.user=dict(id="owner",plan=dict(id="FREE",monthlyBasePriceUsd=0,monthlyUsageCreditsUsd=5))
        self.limits=dict(limits=dict(maxMonthlyUsageUsd=5),current=dict(monthlyUsageUsd=0))

    def test_no_dataset_connection(self):
        self.assertTrue(providers.configured("Apify"))
        with patch.object(actor,"PIN",Path("nonexistent-pin")),patch.object(actor,"api",side_effect=[self.user,self.limits]) as api:
            self.assertEqual(providers.call(self.db,"Apify",test=True),[])
            self.assertEqual([v.args[0] for v in api.call_args_list],["users/me","users/me/limits"])

    def test_deny_cost_risks(self):
        for user,limits in [(dict(self.user,plan=dict(self.user["plan"],id="Paid")),self.limits),
                            (self.user,dict(self.limits,current=dict(monthlyUsageUsd=.99))),
                            (self.user,dict(self.limits,limits=dict(maxMonthlyUsageUsd=7)))]:
            with patch.object(actor,"api",side_effect=[user,limits]), self.assertRaises(ValueError):
                actor.preflight()
        valid=dict(userId="owner",name=actor.NAME,isPublic=False,actorPermissionLevel="LIMITED_PERMISSIONS")
        for fields in [dict(isPublic=True),dict(userId="other"),dict(pricingInfos=[{"pricingModel":"PAY_PER_EVENT"}])]:
            with self.assertRaises(ValueError):
                actor.verify(dict(valid,**fields),"owner")

    def test_dataset_from_completed_run(self):
        pin=dict(actor="private",number="0.1.1",build="approved")
        item=dict(id=876,type="node",lat=3.5,lon=101.5,tags=dict(name="Fixture",amenity="restaurant"))
        run=dict(id="job",actId="private",buildId="approved",status="SUCCEEDED",defaultDatasetId="assigned")
        with patch("discovery.resolve",return_value=self.place),patch.object(actor,"approved",return_value=pin),patch.object(actor.time,"sleep"):
            with patch.object(actor,"api",side_effect=[dict(run,status="RUNNING"),run,[item]]) as api:
                rows=actor.launch(self.db,self.cfg,lambda *_:None)
                self.assertEqual(rows[0]["source"],"https://www.openstreetmap.org/node/876")
                self.assertEqual(api.call_args_list[-1].args[0],"datasets/assigned/items")
                self.assertEqual(api.call_args_list[0].args[1]["limit"],3)
            for changes in ({"status":"FAILED"},{"buildId":"changed"},{"defaultDatasetId":"../../untrusted"}):
                with patch.object(actor,"api",return_value=dict(run,**changes)) as api,self.assertRaises(ValueError):
                    actor.launch(self.db,self.cfg,lambda *_:None)
                self.assertEqual(api.call_count,1)

    def test_campaign_import(self):
        import campaign
        import company
        company.save(self.db,dict(company="DigiBee",Apify=True))
        cfg=dict(storage.DEFAULT,**self.cfg,provider="Apify",service="SEO")
        items=[dict(id=987,type="node",lat=3.5,lon=101.5,tags=dict(name="Fixture",amenity="restaurant"))]
        job=dict(id="job",actId="private",buildId="approved",status="SUCCEEDED",defaultDatasetId="dynamic")
        with patch("discovery.resolve",return_value=self.place),patch("enrichment.wikidata"),patch("discovery.discover") as fallback, \
             patch.object(actor,"approved",return_value=dict(actor="private",build="approved",number="0.1.1")), \
             patch.object(actor,"api",side_effect=[job,items]),patch.object(providers,"LAST",{}):
            rid=campaign.run(self.db,cfg)
            fallback.assert_not_called()
            rows=storage.rows(self.db,rid)
            self.assertEqual(rows[0]["provider"],"Apify")
            self.assertEqual(rows[0]["name"],"Fixture")

    def test_occasional_source(self):
        from actor import main
        data=dict(category="restaurant",bounds=[3.48,101.48,3.51,101.51],relation=100,limit=3,
                  extent=[101.4,3.6,101.6,3.4],city="Kuala Lumpur",country="MY",occasionalFallback=True)
        p=dict(city="Kuala Lumpur",countrycode="MY",name="Fixture",osm_key="amenity",osm_value="restaurant",
               osm_type="N",osm_id=123)
        features=[dict(properties=d,geometry=dict(coordinates=[101.5,3.5])) for d in
                  [p,dict(p,city="Elsewhere"),dict(p,countrycode="GB"),dict(p,osm_value="bar")]]
        with patch.object(main,"request",side_effect=[ValueError(),dict(features=features)]):
            rows=main.lookup(data)
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]["via"],"Photon")
        with patch.object(main,"request",side_effect=ValueError()) as req,self.assertRaises(ValueError):
            main.lookup(dict(data,occasionalFallback=False))
        self.assertEqual(req.call_count,1)
