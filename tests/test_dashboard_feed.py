import unittest
from unittest.mock import patch
from cloud.build_dashboard import uma_penca_snapshot

class DashboardFeedTests(unittest.TestCase):
    @patch.dict("os.environ", {"CATALOG_MODE":"all"}, clear=True)
    def test_missing(self):
        self.assertEqual(uma_penca_snapshot()["status"], "not_configured")

    @patch.dict("os.environ", {"CATALOG_MODE":"all", "UMAPENCA_FEED_URL": "configured"}, clear=True)
    @patch("cloud.build_dashboard.download", side_effect=RuntimeError("Feed download failed: HTTP 404"))
    def test_unavailable(self, download):
        self.assertEqual(uma_penca_snapshot(), {"status":"unavailable","error":"Feed download failed: HTTP 404","products":[]})

    @patch.dict("os.environ", {"CATALOG_MODE":"all", "UMAPENCA_FEED_URL": "configured"}, clear=True)
    @patch("cloud.build_dashboard.download", return_value=b"xml")
    @patch("cloud.build_dashboard.parse_feed", return_value={"a":{"id":"a"}})
    def test_live(self, parse, download):
        self.assertEqual(uma_penca_snapshot(), {"status":"live","products":[{"id":"a"}]})

    @patch.dict("os.environ", {"UMAPENCA_FEED_URL":"configured"}, clear=True)
    @patch("cloud.build_dashboard.download")
    def test_paused_by_default(self, download):
        self.assertEqual(uma_penca_snapshot(), {"status":"paused","products":[]})
        download.assert_not_called()
