import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from creative_engine import storyboard, render_preview

class CreativeTests(unittest.TestCase):
    def test_blocked(self):
        self.assertEqual(storyboard({"design_id":"1","status":"catalog_review_required"})["status"], "blocked")

    def test_storyboard(self):
        for lang in ("pt","en"):
            result = storyboard({"design_id":"1","status":"pending_review","language":lang,"destination":"https://www.redbubble.com/item"})
            self.assertEqual(sum(s["seconds"] for s in result["scenes"]),12)
            self.assertEqual((result["width"],result["height"]),(1080,1920))
            self.assertFalse(result["publish_allowed"])

    def test_render_command(self):
        with TemporaryDirectory() as d:
            artwork = Path(d)/"art.png"
            artwork.touch()
            with patch("creative_engine.subprocess.run") as run:
                render_preview(artwork, Path(d)/"preview.mp4")
                self.assertEqual(run.call_args.args[0][0],"ffmpeg")
                self.assertTrue(run.call_args.kwargs["check"])

    def test_missing_asset(self):
        with TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                render_preview(Path(d)/"missing.png",Path(d)/"preview.mp4")
