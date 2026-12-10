import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from command_center import render,snapshot

class CommandCenterTests(unittest.TestCase):
    def test_snapshot(self):
        with TemporaryDirectory() as d:
            data=snapshot(Path(d)/"test.db")
            self.assertIn("catalog",data)
            self.assertEqual(data["editorial_queue"],[])
            self.assertFalse(data["external_actions"])
            self.assertIn("ShadowInk Command Center",render(data))

    def test_escape(self):
        page=render({"generated_at":"now","catalog":[{"title":"<script>alert(1)</script>"}]})
        self.assertNotIn("<script>",page)
        self.assertIn("&lt;script&gt;",page)
