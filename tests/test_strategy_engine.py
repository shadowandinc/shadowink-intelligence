import unittest
from datetime import date
from strategy_engine import strategies

class StrategyTests(unittest.TestCase):
    def setUp(self):
        self.row = {"design_id":"rb-1","title":"Portal","collection":"Dark Gothic","status":"verified","product_url":"https://www.redbubble.com/i/art/1"}

    def test_unverified(self):
        self.row["status"] = "needs_review"
        self.assertEqual(strategies([self.row], {})[0]["status"], "catalog_review_required")

    def test_exploratory(self):
        rows = strategies([self.row], {})
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(r["basis"] == "exploratory" and not r["publish_allowed"] and r["budget_cents"] == 0 for r in rows))

    def test_evidence(self):
        evidence = {("gothic art","US","en"): {"collected_on":date.today().isoformat(),"monthly_volume":100,"difficulty":20}}
        us = strategies([self.row], evidence)[1]
        self.assertEqual(us["keyword"], "gothic art")
        self.assertEqual(us["basis"], "search_evidence")

    def test_wrong_domain(self):
        self.row["product_url"] = "https://redbubble.com.example.org/item"
        self.assertEqual(strategies([self.row], {})[0]["status"], "catalog_review_required")
