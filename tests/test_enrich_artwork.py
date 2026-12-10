import unittest
from unittest.mock import patch

class EnrichmentTests(unittest.TestCase):
    def test_review_only(self):
        from cloud.enrich_artwork import enrich
        row={"design_id":"test","title":"Test","collection":"Dark Gothic","status":"verified"}
        with patch("cloud.enrich_artwork.analyze",return_value={"tone":"dark"}):
            result=enrich(row,"unused")
        self.assertIn("paleta escura",result["drafts"]["pt"]["keyword_candidates"])
        self.assertFalse(result["publish_allowed"])
        self.assertIsNone(result["keyword_metrics"])
        self.assertIsNone(result["semantic"])
