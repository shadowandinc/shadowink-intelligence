import unittest
from decimal import Decimal
from shadowink.core import Product, plan

def product(id="a", available=True, price="10"):
    return Product(id, "Demo", "https://example.com/product", Decimal(price), available)

class PlannerTests(unittest.TestCase):
    def test_excludes_unavailable(self):
        self.assertEqual(len(plan([product(), product("b", False)])), 1)
    def test_requires_review_and_zero_budget(self):
        campaign = plan([product()])[0]
        self.assertEqual(campaign.status, "pending_review")
        self.assertEqual(campaign.budget_cents, 0)
    def test_limit(self):
        self.assertEqual(plan([product()], 0), [])
    def test_duplicates(self):
        with self.assertRaises(ValueError):
            plan([product(), product()])
    def test_negative_price(self):
        with self.assertRaises(ValueError):
            product(price="-1")
    def test_invalid_limit(self):
        with self.assertRaises(ValueError):
            plan([], 101)
