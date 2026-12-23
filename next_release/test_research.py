import unittest
from unittest.mock import patch
import audit
import campaign
import enrichment
import research
import storage
import drafts

CFG=dict(company="Sample",provider="OpenStreetMap",industry="Restaurant",category="Restaurant",
         offers=["SEO","Digital marketing"],service="SEO, Digital marketing",city="London",
         country="GB",limit=2,icp={"threshold":60})


def listing(name="Bluebird",site="https://www.bluebird.example"):
    return dict(name=name,source="https://example.org/"+name,location="London, England, GB",website=site,
                provider="OpenStreetMap",phone="+442345678900",email="",address="A",attribution="fixture",
                whatsapp_link="",sources={})


class ResearchTests(unittest.TestCase):
    def test_history(self):
        db=storage.connect(":memory:")
        rid=storage.start(db,CFG)
        storage.save(db,rid,listing())
        other=listing("Blue Bird","")
        other["location"]="London, GB"
        rows,stats=research.select(db,[other,listing("B","http://bluebird.example/x"),listing("Jalan Alor Food Stalls",""),listing("Oak","")],CFG)
        self.assertEqual([x["name"] for x in rows],["Oak"])
        self.assertEqual(stats,dict(duplicates=2,irrelevant=1,candidates=4))

    def test_no_invented_absence(self):
        row=listing(site="")
        research.prepare(row)
        row.update(audit="No website listed",evidence={"SEO":["No text H1"]})
        research.assess(row,dict(CFG,icp={"threshold":1}))
        self.assertFalse(row["qualified"])
        self.assertEqual(row["need"],0)
        self.assertEqual(row["verification"]["whatsapp_link"],"Unknown")
        with patch("campaign.draft") as fake:
            campaign.generate(None,1,CFG,row)
            fake.assert_not_called()

    def test_official_site(self):
        row=listing()
        research.prepare(row)
        html=('<html><head><title>Bluebird</title></head><body>Bluebird London. We are hiring. '
              '<a href="mailto:info@bluebird.example">Email</a><a href="https://wa.me/442345678900">Chat</a>'
              '<script type="application/ld+json">{"@type":"Organization","name":"Bluebird","numberOfEmployees":15,'
              '"employee":{"name":"Fixture","jobTitle":"Director"}}</script>'+ "details "*36+"</body></html>")
        check=audit.inspect_html(html,row["website"],CFG["offers"],True,row["name"])
        enrichment.enrich(row,check,None)
        row.update(check)
        research.assess(row,dict(CFG,icp={"roles":["Director"],"min_size":10}))
        self.assertTrue(row["qualified"])
        self.assertEqual(row["fit"],40)
        self.assertEqual(row["need"],40)
        self.assertNotEqual(row["technical_score"],row["sales_score"])
        self.assertEqual(row["verification"]["email"],"Business site")
        self.assertEqual(row["verification"]["whatsapp_link"],"Business site")
        self.assertIn("Hiring",row["signals"])
        research.assess(row,dict(CFG,icp={"min_size":20}))
        self.assertFalse(row["qualified"])
        research.assess(row,dict(CFG,icp={"signals":[]}))
        self.assertFalse(row["qualified"])

    def test_false_identity(self):
        row=listing()
        research.prepare(row)
        check=dict(final_url=row["website"],_records=[({"email":"info@other.example"},"Other company in London",[])])
        enrichment.enrich(row,check,None)
        self.assertEqual(row["email"],"")
        self.assertFalse(row.get("identity_verified",False))

    def test_business_signal_without_technical_defect(self):
        row=listing()
        research.prepare(row)
        row.update(audit="Checked",identity_verified=True,technical_score=0,score=0,
                   signals={"Supplier requests":"Request for proposals for SEO"})
        research.assess(row,CFG)
        self.assertTrue(row["qualified"])
        self.assertEqual(row["need"],35)
        self.assertEqual(list(row["sales_evidence"]),["SEO"])
        research.assess(row,dict(CFG,icp={"threshold":90}))
        self.assertFalse(row["qualified"])

    def test_weak_evidence_gate_and_claims(self):
        row=listing()
        research.prepare(row)
        finding="No social preview image tag was found on the page."
        row.update(audit="Checked",identity_verified=True,email="info@bluebird.example",
                   evidence={"Digital marketing":[finding]},points={finding:20})
        research.assess(row,CFG)
        self.assertEqual(row["need"],15)
        self.assertEqual(row["sales_score"],57)
        self.assertFalse(row["qualified"])
        self.assertFalse(drafts.safe_message("We helped a similar site, Bluebird. Can we call?",row,"Email"))
        self.assertFalse(drafts.safe_message("Bluebird. Call? Meet?",row,"Email"))

    def test_suggestion_restricted(self):
        with patch("drafts.ready",return_value=True),patch.dict("os.environ",GEMINI_API_KEY="fixture"),patch("requests.post") as send:
            send.return_value.status_code=200
            send.return_value.json.return_value={"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":"99"}]}}]}
            self.assertIsNone(drafts.recommend({"Other":["Observation"]}))

    def test_lookup_requires_coordinates(self):
        row=listing(site="")
        row.update(wikidata="Q12",coordinates="51.5,-0.1")
        def statement(value):
            return [{"rank":"normal","mainsnak":{"datavalue":{"value":value}}}]
        pos=dict(latitude=20,longitude=0)
        entity=dict(labels={"en":{"value":"Bluebird"}},claims=dict(P625=statement(pos),P856=statement("https://bluebird.example")))
        with patch("enrichment.fetch",return_value={"entities":{"Q12":entity}}):
            enrichment.wikidata([row],lambda *args:None)
            self.assertFalse(row["website"])
            pos.update(latitude=51.5,longitude=-.1)
            enrichment.wikidata([row],lambda *args:None)
            self.assertEqual(row["sources"]["website"],"https://www.wikidata.org/wiki/Q12")
