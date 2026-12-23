import unittest,tempfile,sqlite3
from unittest.mock import patch
from pathlib import Path
import storage,maintenance,composer,campaign,discovery,voyage,providers
from business_tables import campaign_label


class QA(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db=storage.connect(str(Path(tmp.name)/"test.db"))
        self.addCleanup(self.db.close)
        self.cfg=dict(automatic=True,provider="Wikivoyage",company="DigiBee",category="Shopping",city="Kuala Lumpur",country="MY",limit=5,service="SEO")
        self.r=storage.start(self.db,self.cfg)
        self.x=dict(name="Test Shop",source="https://example.org",draft="Hello Test Shop",score=45,campaign=self.r)
        storage.save(self.db,self.r,self.x)

    def test_backup_and_reset(self):
        db=self.db
        with db:
            db.execute("INSERT INTO usage_log VALUES('Apify','today')")
            db.execute("INSERT INTO research_budget VALUES(1,9,90)")
            db.execute("INSERT INTO research_history(run) VALUES(1)")
        composer.save_edit(db,self.x,"Email","Hello Test Shop today",0)
        before=maintenance.signature(db)
        path=maintenance.reset(db,maintenance.CONFIRM,before)
        backup=sqlite3.connect(path)
        try:
            self.assertEqual(before,maintenance.signature(backup))
        finally:
            backup.close()
        after=maintenance.signature(db)
        for k,v in before.items():
            if k not in maintenance.TABLES and k!="run_floor":
                self.assertEqual(after[k],v)
        for k in maintenance.TABLES:
            self.assertEqual(db.execute("SELECT count(*) FROM "+k).fetchone()[0],0)
        self.assertGreater(storage.start(db,self.cfg),self.r)

    def test_stop_reset(self):
        before=maintenance.signature(self.db)
        with self.assertRaises(ValueError):
            maintenance.reset(self.db,"",before)
        with patch("maintenance.backup",side_effect=OSError),self.assertRaises(OSError):
            maintenance.reset(self.db,maintenance.CONFIRM,before)
        self.assertEqual(before,maintenance.signature(self.db))
        storage.start(self.db,self.cfg)
        with self.assertRaises(ValueError):
            maintenance.reset(self.db,maintenance.CONFIRM,before)

    def test_edit_identity(self):
        x=self.x
        composer.save_edit(self.db,x,"Email","Test Shop update",0)
        self.assertEqual(composer.saved(self.db,x,"Email"),("Test Shop update",1))
        self.assertEqual(composer.saved(self.db,dict(x,campaign=2),"Email"),("",0))
        for text,n in [("Wrong business",1),("Test Shop stale",0)]:
            with self.assertRaises(ValueError):
                composer.save_edit(self.db,x,"Email",text,n)

    def test_fallback(self):
        with patch("voyage.discover",return_value=[]),patch("discovery.discover",return_value=[]) as maps,patch("enrichment.wikidata"):
            for category in ("Shopping","Accommodation"):
                campaign.run(self.db,dict(self.cfg,category=category))
                self.assertEqual(maps.call_args.args[2],category)
            campaign.run(self.db,dict(self.cfg,automatic=False))
            self.assertEqual(maps.call_count,2)

    def test_cache_identity(self):
        row=dict(name="Test Shop",location="London, GB",category="Shopping")
        with patch("firecrawl_client.call",return_value={"data":{"web":[]}}) as search:
            for v in (row,row,dict(row,location="York, GB"),dict(row,category="Accommodation")):
                providers.candidate(self.db,v)
            self.assertEqual(search.call_count,3)

    def test_guide(self):
        page=dict(title="KL",text={"*":'<h2>Buy [edit]</h2><div class="vcard"><span class="listing-name">Test</span></div>'})
        self.assertEqual(len(voyage.listings(page,"Shopping","MY")),1)
        self.assertFalse(voyage.listings(page,"Accommodation","MY"))

    def test_labels(self):
        run=dict(config=self.cfg,started="2026-12-23",leads=[])
        self.assertNotEqual(campaign_label(dict(run,id=12)),campaign_label(dict(run,id=13)))
