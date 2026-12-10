import unittest
from datetime import date
from market_intelligence import score, build_queue

class MarketTests(unittest.TestCase):
    def test_missing(self):
        self.assertIsNone(score(None))

    def test_fresh(self):
        row = {"collected_on": "2026-01-01", "monthly_volume": 100, "difficulty": 20}
        self.assertGreater(score(row, date(2026, 1, 2)), 0)
        self.assertIsNone(score(row, date(2026, 5, 1)))

    def test_queue(self):
        row = {"design_id": "rb-1", "title": "Portal", "collection": "Dark Gothic", "status": "needs_review"}
        queue = build_queue([row], {})
        self.assertEqual(len(queue), 6)
        self.assertTrue(all(r["status"] == "research_required" for r in queue))
        self.assertTrue(all(r["priority"] is None for r in queue))
