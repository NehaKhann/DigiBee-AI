"""Geographic regression tests with local GeoNames and isolated map responses."""
import os
import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest

import discovery
import locations


class LocationTests(unittest.TestCase):
    def test_regions_and_namesakes(self):
        usa=locations.options("US")
        self.assertEqual(usa["Illinois · Region"]["kind"],"region")
        il=usa["Springfield, Illinois"]
        mo=usa["Springfield, Missouri"]
        self.assertNotEqual(il["geonames_id"],mo["geonames_id"])
        feature={"properties":{"countrycode":"US","type":"city","name":"Springfield",
                               "osm_type":"R","osm_id":126326,"extent":[-90,40,-89,39]},
                 "geometry":{"coordinates":[-89.644,39.799]}}
        self.assertTrue(locations.corresponds(il,feature))
        self.assertFalse(locations.corresponds(mo,feature))
        with patch("discovery.fetch",return_value={"features":[feature]}):
            with self.assertRaises(ValueError):
                discovery.resolve("US","Springfield, Missouri",lambda *_:None,mo)

    def test_picker(self):
        with patch.dict(os.environ,DIGIBEE_DB=":memory:",GEMINI_API_KEY=""):
            app=AppTest.from_file("app.py",default_timeout=40).run()
            next(b for b in app.button if b.label=="AI Agent").click().run()
            def button(label):
                return next(b for b in app.button if b.label==label)
            def switch(name):
                app.selectbox(key="target_country").select(name).run()
                self.assertFalse(app.exception)
                self.assertIsNone(app.selectbox(key="place_choice").value)
                self.assertTrue(button("Start campaign").disabled)
            app.selectbox(key="place_choice").select("Kuala Lumpur").run()
            self.assertFalse(button("Start campaign").disabled)
            switch("United Kingdom")
            self.assertNotIn("Kuala Lumpur",app.selectbox(key="place_choice").options)
            app.selectbox(key="place_choice").select("London, England").run()
            self.assertFalse(button("Start campaign").disabled)
            app.selectbox(key="place_choice").select(locations.CUSTOM).run()
            app.text_input(key="custom_input").set_value("Soho, London").run()
            self.assertTrue(button("Start campaign").disabled)
            feature=dict(properties=dict(name="Soho",city="London",state="England",type="district",
                                         osm_type="R",osm_id=17710512),geometry=dict(coordinates=[-.135,51.514]))
            with patch("discovery.resolve",return_value=feature):
                button("Check location").click().run()
            self.assertFalse(button("Start campaign").disabled)
            app.text_input(key="custom_input").set_value("Other").run()
            self.assertTrue(button("Start campaign").disabled)
            switch("Malaysia")
            switch("United Kingdom")
            self.assertNotIn("verified_place",app.session_state)
