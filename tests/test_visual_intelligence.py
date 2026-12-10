import tempfile
import unittest
from pathlib import Path
try:
    from PIL import Image
except ImportError:
    Image = None

@unittest.skipIf(Image is None, "Pillow not installed")
class VisualTests(unittest.TestCase):
    def test_dark_portrait(self):
        from cloud.visual_intelligence import analyze
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"art.png"
            Image.new("RGB",(20,40),(10,10,10)).save(p)
            result=analyze(p)
            self.assertEqual(result["tone"],"dark")
            self.assertEqual(result["orientation"],"portrait")
            self.assertFalse(result["publish_allowed"])
            self.assertEqual(result["palette"][0]["share"],1)
