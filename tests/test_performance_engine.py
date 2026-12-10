import unittest
from publishing_engine import connect, enqueue, approve, record_manual_publication
from performance_engine import initialize, record, report

class PerformanceTests(unittest.TestCase):
    def setUp(self):
        self.db = connect(":memory:")
        self.addCleanup(self.db.close)
        initialize(self.db)
        self.ident = enqueue(self.db, {"status":"draft","destination":"https://www.redbubble.com/item"}, "pinterest", "2025-01-01T00:00:00Z")
        approve(self.db,self.ident,"reviewer")
        record_manual_publication(self.db,self.ident,"https://www.pinterest.com/pin/1")

    def save(self, **metrics):
        record(self.db,self.ident,"2025-01-01T00:00:00Z","2025-01-08T00:00:00Z","manual export","BRL",**metrics)

    def test_rates(self):
        self.save(views=100,clicks=10,sales=2,artist_margin_cents=2000,campaign_cost_cents=500)
        row = report(self.db,self.ident)[0]
        self.assertEqual(row["sales_per_click"],0.2)
        self.assertEqual(row["net_contribution_cents"],1500)
        self.assertEqual(row["roi"],3)

    def test_missing(self):
        self.save(views=0)
        row = report(self.db,self.ident)[0]
        self.assertIsNone(row["roi"])
        self.assertIsNone(row["clicks_per_view"])

    def test_invalid(self):
        with self.assertRaises(ValueError):
            self.save(clicks=-1)

    def test_free_campaign(self):
        self.save(artist_margin_cents=500,campaign_cost_cents=0)
        row = report(self.db,self.ident)[0]
        self.assertEqual(row["net_contribution_cents"],500)
        self.assertIsNone(row["roi"])
