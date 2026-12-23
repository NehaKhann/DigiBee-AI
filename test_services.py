import os
import tempfile
import unittest
from unittest.mock import patch,Mock

from streamlit.testing.v1 import AppTest

import audit
import campaign
import drafts
import services
import storage


def page(content,offers):
    html="<html><head><title>Test</title></head><body><h1>Store</h1>"+content+" details "*35+"</body></html>"
    return audit.inspect_html(html,"https://example.org",offers)


class ServiceTests(unittest.TestCase):
    def test_non_seo(self):
        html="<button>Add to cart</button>"
        a=page(html,["Product SEO","Product schema markup","AI chatbots"])
        self.assertEqual(a["score"],25)
        self.assertEqual(list(a["evidence"]),["Product SEO","Product schema markup"])
        self.assertEqual(page(html,["WordPress","Blockchain development"])["score"],0)
        self.assertGreater(page("Call us to book today",["Booking systems"])["score"],0)
        self.assertGreater(page("Frequently asked questions",["AI chatbots"])["score"],0)
        self.assertEqual(page("Frequently asked questions",["SSL setup & support"])["score"],0)

    def test_profiles(self):
        self.assertIn("Google Ads management",services.options(storage.DEFAULT))
        self.assertEqual(services.options(dict(company="Other",services="Custom offer, custom OFFER")),["Custom offer"])
        self.assertGreater(page("Custom offer",["Custom offer"])["score"],0)
        self.assertEqual(page("Something else",["Custom offer"])["score"],0)
        self.assertTrue(all(url.startswith((services.D,services.K)) for _,url,_ in services.CATALOG.values()))

    def test_priority(self):
        rows=[dict(name="Hotel",website="https://example.org"),dict(name="Shop",website="https://example.com",listing_signals="orders shop")]
        self.assertEqual(services.prioritize(rows,["E-commerce"])[0]["name"],"Shop")
        self.assertEqual(services.prioritize(rows,["BeeHive hotel management"])[0]["name"],"Hotel")

    def test_draft_excludes_nonmatches(self):
        offers=["Booking systems","NFT & collectible platforms"]
        config=dict(storage.DEFAULT,service=", ".join(offers),offers=offers)
        lead=dict(page("Call to book",offers),name="Test")
        response=Mock(status_code=200)
        response.json.return_value={"candidates":[{"content":{"parts":[{"text":"draft"}]},"finishReason":"STOP"}]}
        with patch.dict(os.environ,GEMINI_API_KEY="fixture",GEMINI_FREE_ONLY="true"),patch("requests.post",return_value=response) as send:
            for kind in drafts.CHANNELS:
                self.assertEqual(drafts.draft(config,lead,kind)[0],"draft")
                prompt=send.call_args.kwargs["json"]["contents"][0]["parts"][0]["text"]
                self.assertIn("Booking systems",prompt)
                self.assertNotIn("collectible",prompt)

    def test_campaign_snapshot(self):
        offers=["Social media marketing","Booking systems"]
        cfg=dict(storage.DEFAULT,provider="Manual",manual="Test | https://example.org",country="GB",
                 city="London",limit=1,category="Hotel",offers=offers,service=", ".join(offers))
        db=storage.connect(":memory:")
        with patch("campaign.audit",return_value=page("Call to book",offers)) as check:
            rid=campaign.run(db,cfg)
            self.assertEqual(check.call_args.args,("https://example.org",offers))
            self.assertTrue(check.call_args.kwargs["research"])
        row=storage.rows(db,rid)[0]
        self.assertEqual(set(row["evidence"]),set(offers))
        self.assertIn(b"Booking systems",storage.export([row]))
        db.close()

    def test_settings_and_switch(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder, patch.dict(os.environ,DIGIBEE_DB=folder+"/test.db",GEMINI_API_KEY=""):
            a=AppTest.from_file("app.py",default_timeout=40).run()
            def click(label):
                next(b for b in a.button if b.label==label).click().run()
                self.assertFalse(a.exception)
            click("Settings")
            a.radio[0].set_value("New profile").run()
            a.text_input[0].set_value("Another company")
            a.text_area[0].set_value("Custom offer\nCustom service")
            click("Create profile")
            click("AI Agent")
            self.assertEqual(a.multiselect[0].options,["Custom · Custom offer","Custom · Custom service"])
            a.selectbox[0].select("DigiBee").run()
            self.assertIn("SEO & search visibility · SEO",a.multiselect[0].options)
            self.assertNotIn("Custom · Custom offer",a.multiselect[0].options)
            a.multiselect[0].set_value(["WordPress","AI chatbots"]).run()
            self.assertEqual(a.multiselect[0].value,["WordPress","AI chatbots"])
