"""Offline failure simulations only. No live sources or user database."""
import unittest
from unittest.mock import patch, Mock

import campaign
import discovery
import public_data as net
import storage

PLACE=dict(properties=dict(name="Soho",countrycode="GB",city="London",type="district",
                           osm_type="R",osm_id=30,extent=[-1,52,0,51]),
           geometry=dict(coordinates=[-.13,51.51]))
ITEM=dict(type="node",id=10,lat=51.51,lon=-.13,tags=dict(amenity="restaurant",name="fixture"))


def response(status,body,headers=None):
    return Mock(status_code=status,headers=headers or {},json=Mock(return_value=body))


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        net._next.clear()
        net._cache.clear()
        self.pause=patch("public_data.time.sleep").start()
        self.addCleanup(patch.stopall)

    def test_backoff_cache(self):
        with patch("requests.get",side_effect=[response(502,{}),response(503,{}),response(200,{"features":[PLACE]})]) as get:
            for _ in range(2):
                net.fetch("https://example.org",{},"features",Mock(),attempts=3)
            self.assertEqual(get.call_count,3)
            self.pause.assert_any_call(2)
            self.pause.assert_any_call(4)

    def test_rate_limit(self):
        with patch("requests.get",return_value=response(429,{},{"Retry-After":"120"})) as req:
            for _ in range(2):
                with self.assertRaises(net.Unavailable):
                    net.fetch("https://example.org",{},"features",Mock())
            self.assertEqual(req.call_count,1)

    def test_geography(self):
        with patch("discovery.fetch",return_value={"features":[PLACE]}):
            for country,city in [("MY","Soho"),("GB","Soho, Birmingham")]:
                with self.assertRaises(ValueError):
                    discovery.resolve(country,city,Mock())
            self.assertEqual(discovery.resolve("GB","Soho, London",Mock()),PLACE)

    def test_endpoint_rotation(self):
        with patch("discovery.resolve",return_value=PLACE),patch("requests.post",side_effect=[
                response(502,{}),response(504,{}),response(200,{"elements":[ITEM]})]) as post:
            rows=discovery.discover("GB","Soho, London","Restaurants",5)
            self.assertEqual([c.args[0] for c in post.call_args_list],[*discovery.ENDPOINTS[:1],*discovery.ENDPOINTS])
            self.assertEqual(rows[0]["source"],"https://www.openstreetmap.org/node/10")
            self.assertIn('["amenity"="restaurant"]',post.call_args.kwargs["data"]["data"])

    def test_partial_data_and_fallback(self):
        with patch("discovery.resolve",return_value=PLACE),patch("discovery.fetch",side_effect=[
                {"remark":"timeout","elements":[ITEM]},net.Unavailable()]), \
                patch("voyage.restaurants",return_value=[]) as guide,patch("discovery.photon_rows",side_effect=net.Unavailable()):
            rows=discovery.discover("GB","Soho, London","Restaurant",5)
            guide.assert_called_once()
            self.assertEqual(len(rows),1)

    def test_exact_district_and_industry(self):
        base=dict(osm_key="amenity",osm_value="restaurant",city="London",district="Soho",countrycode="GB",
                  name="fixture",osm_type="N",osm_id=8)
        results=[dict(properties=dict(base,**changes),geometry=PLACE["geometry"])
                 for changes in ({},{"district":"Chinatown"},{"osm_value":"cafe"},{"countrycode":"US"})]
        with patch("discovery.fetch",return_value={"features":results}):
            self.assertEqual(len(list(discovery.photon_rows("GB","Soho",PLACE,"restaurant",Mock()))),1)

    def test_failure_during_audit(self):
        db=storage.connect(":memory:")
        row=discovery.osm_row(ITEM,"Soho","GB","restaurant",PLACE)
        config=dict(provider="OpenStreetMap",country="GB",city="Soho",category="Restaurant",limit=1,service="SEO")
        with patch("discovery.discover",return_value=[row]),patch("enrichment.wikidata"),patch("campaign.audit",side_effect=RuntimeError()):
            rid=campaign.run(db,config)
            self.assertEqual(storage.rows(db,rid)[0]["audit"],"Website check failed")
