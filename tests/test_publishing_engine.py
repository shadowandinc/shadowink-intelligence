import unittest
from publishing_engine import connect, enqueue, approve, due, record_manual_publication

class PublishingTests(unittest.TestCase):
    def setUp(self):
        self.db = connect(":memory:")
        self.addCleanup(self.db.close)
        self.draft = {"status":"draft","design_id":"1","destination":"https://www.redbubble.com/item","caption":"Art"}
        self.when = "2026-12-10T12:00:00-03:00"

    def test_duplicate_and_review(self):
        ident = enqueue(self.db,self.draft,"pinterest",self.when)
        self.assertEqual(ident,enqueue(self.db,self.draft,"pinterest",self.when))
        self.assertEqual(due(self.db,self.when),[])
        approve(self.db,ident,"Paulo")
        self.assertEqual(len(due(self.db,self.when)),1)
        self.assertIn("utm_source=pinterest",due(self.db,self.when)[0]["tracking_url"])
        record_manual_publication(self.db,ident,"https://www.pinterest.com/pin/1")
        self.assertEqual(due(self.db,self.when),[])

    def test_timezone(self):
        with self.assertRaises(ValueError):
            enqueue(self.db,self.draft,"pinterest","2026-12-10T12:00:00")

    def test_blocked(self):
        self.draft["status"]="blocked"
        with self.assertRaises(ValueError):
            enqueue(self.db,self.draft,"pinterest",self.when)
