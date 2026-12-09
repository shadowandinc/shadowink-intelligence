import unittest
import tempfile
from pathlib import Path
from shadowink.catalog import parse_feed, sync

FEED = b"""<rss xmlns:g="http://base.google.com/ns/1.0"><channel><item>
<g:id>1</g:id><title>Caneca</title><link>https://example.com/1</link>
<g:price>30.00 BRL</g:price><g:availability>in stock</g:availability>
<g:image_link>https://example.com/image.png</g:image_link></item></channel></rss>"""

class CatalogTests(unittest.TestCase):
    def test_parse(self):
        row = parse_feed(FEED)["1"]
        self.assertEqual(row["price"],"30.00")
        self.assertTrue(row["available"])
    def test_empty(self):
        with self.assertRaises(ValueError):
            parse_feed(b"<rss><channel/></rss>")
    def test_unsafe(self):
        with self.assertRaises(ValueError):
            parse_feed(b"<!DOCTYPE rss><rss/>")
    def test_sync(self):
        with tempfile.TemporaryDirectory() as d:
            db = Path(d)/"catalog.db"
            rows = parse_feed(FEED)
            self.assertEqual(sync(db,rows)["new"],["1"])
            self.assertEqual(sync(db,rows)["new"],[])
            rows["1"]["price"]="35"
            self.assertEqual(sync(db,rows)["updated"],["1"])
            self.assertEqual(sync(db,{"2":dict(rows["1"],id="2")})["removed"],["1"])
