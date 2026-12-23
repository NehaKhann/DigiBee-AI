import unittest
from unittest.mock import patch
import activity
import widgets


class ActivityTests(unittest.TestCase):
    def test_retry(self):
        run=dict(config=dict(limit=5,provider="OpenStreetMap"),started="today",status="Failed",leads=[],
                 log="Trying again in 2 seconds… · endpoint\nTrying another map service…\nHTTP 502")
        html=activity.markup(activity.events(run))
        self.assertLess(html.index("Automatic retry"),html.index("Switching"))
        self.assertIn("Search failed",html)
        self.assertNotIn("endpoint",html)
        self.assertNotIn("502",html)

    def test_zero(self):
        run=dict(status="Saved",leads=[dict(sales_score=40,researched=True,need=0)])
        kind,title,reason=activity.outcome(run)
        self.assertEqual(kind,"warn")
        self.assertIn("service match",reason)
        run["leads"]=[{}]
        self.assertEqual(activity.outcome(run)[0],"info")

    @patch("widgets.st.html")
    def test_contact(self,render):
        widgets.public_contacts(dict(name="<test>",phone="+60 12345",website="javascript:alert(1)"))
        html=render.call_args.args[0]
        self.assertIn("tel:+6012345",html)
        self.assertNotIn("wa.me",html)
        self.assertNotIn('href="javascript:',html)
        self.assertNotIn("<test>",html)
