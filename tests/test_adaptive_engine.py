import unittest
from publishing_engine import connect,enqueue,approve,record_manual_publication
from performance_engine import initialize,record
from adaptive_engine import recommendations

class AdaptiveTests(unittest.TestCase):
    def test_learning(self):
        db=connect(":memory:")
        self.addCleanup(db.close)
        initialize(db)
        self.assertEqual(recommendations(db),[])
        for i in range(3):
            ident=enqueue(db,{"status":"draft","design_id":"a","language":"en","destination":"https://www.redbubble.com/item","caption":str(i)},"pinterest","2025-01-01T00:00:00Z")
            approve(db,ident,"reviewer")
            record_manual_publication(db,ident,"https://www.pinterest.com/pin/"+str(i))
            record(db,ident,"2025-01-01T00:00:00Z","2025-01-08T00:00:00Z","manual","USD",views=100,clicks=10)
            row=recommendations(db)[0]
            self.assertEqual(row["status"],"eligible_for_comparison" if i==2 else "insufficient_evidence")
        self.assertEqual(row["clicks_per_view"],0.1)
        self.assertFalse(row["automatic_changes"])
