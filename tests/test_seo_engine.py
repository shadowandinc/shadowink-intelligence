import unittest
from seo_engine import generate_drafts

class SEOTests(unittest.TestCase):
    def setUp(self):
        self.row = {"design_id": "rb-1", "title": "Portal", "collection": "Dark Gothic", "status": "needs_review"}

    def test_bilingual(self):
        result = generate_drafts(self.row)
        self.assertEqual(set(result["drafts"]), {"pt", "en"})
        self.assertIsNone(result["keyword_metrics"])

    def test_provisional_title(self):
        result = generate_drafts(self.row)
        self.assertNotIn("Portal", result["drafts"]["en"]["title"])
        self.assertTrue(result["drafts"]["en"]["requires_editorial_review"])

    def test_verified_title(self):
        self.row["status"] = "verified"
        self.assertIn("Portal", generate_drafts(self.row)["drafts"]["en"]["title"])

    def test_unknown_theme(self):
        self.row["collection"] = "Unknown"
        self.assertEqual(generate_drafts(self.row)["drafts"], {})
