import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from publishing_engine import connect
from orchestrator import run
from market_intelligence import FIELDS

class OrchestratorTests(unittest.TestCase):
    def test_pipeline(self):
        with TemporaryDirectory() as d:
            catalog=Path(d)/"catalog.csv"
            evidence=Path(d)/"evidence.csv"
            catalog.write_text("design_id,title,collection,product_url,tags,description,status\na,Portal,Dark Gothic,https://www.redbubble.com/item,,,verified\nb,Raven,Dark Gothic,,,,needs_review\n",encoding="utf-8")
            evidence.write_text(",".join(FIELDS)+"\n",encoding="utf-8")
            db=connect(":memory:")
            self.addCleanup(db.close)
            result=run(catalog,evidence,db)
            self.assertEqual(len(result["market"]),6)
            self.assertEqual(sum(r["status"]=="draft" for r in result["creative"]),2)
            self.assertEqual(result["adaptive"],[])
            self.assertFalse(result["external_actions"])
