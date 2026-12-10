import tempfile
import unittest
from pathlib import Path
from redbubble_catalog import load_catalog, review_queue

HEADER = "design_id,title,collection,product_url,tags,description,status\n"

class RedbubbleCatalogTests(unittest.TestCase):
    def load(self, data):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "catalog.csv"
            path.write_text(HEADER + data, encoding="utf-8")
            return load_catalog(path)

    def test_provisional(self):
        rows = self.load("rb-1,Portal,Dark Gothic,,,,needs_review\n")
        self.assertEqual(rows[0]["platform"], "redbubble")
        self.assertTrue(review_queue(rows)[0]["requires_review"])
        self.assertIn("product_url", review_queue(rows)[0]["missing"])

    def test_duplicate(self):
        row = "rb-1,Portal,Dark Gothic,,,,needs_review\n"
        with self.assertRaises(ValueError):
            self.load(row + row)

    def test_verified_requires_url(self):
        with self.assertRaises(ValueError):
            self.load("rb-1,Portal,Dark Gothic,,,,verified\n")

    def test_verified(self):
        rows = self.load("rb-1,Portal,Dark Gothic,https://example.com/item,gothic,Portal art,verified\n")
        self.assertFalse(review_queue(rows)[0]["requires_review"])
        self.assertEqual(review_queue(rows)[0]["missing"], [])

if __name__ == "__main__":
    unittest.main()
