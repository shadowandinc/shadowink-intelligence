import unittest
from commerce_engine import unify, campaign_drafts

class CommerceTests(unittest.TestCase):
    def test_unavailable(self):
        self.assertEqual(unify({"status":"unavailable","products":[{}]}, []), [])
    def test_uma(self):
        p=dict(id="1",title="Art",price="20",currency="BRL",available=True,url="https://loja.shadownink.com/art")
        rows=unify({"status":"live","products":[p]}, [])
        self.assertEqual(rows[0]["status"],"draft_ready")
        self.assertFalse(campaign_drafts(rows)[0]["publish_allowed"])
        p["available"]=False
        self.assertEqual(campaign_drafts(unify({"status":"live","products":[p]}, [])),[])
    def test_redbubble(self):
        d=dict(design_id="1",title="Art",status="verified",product_url="https://redbubble.com.evil.example/art")
        rows=unify({"status":"unavailable","products":[]},[d])
        self.assertEqual(rows[0]["availability"],"unknown")
        self.assertEqual(campaign_drafts(rows),[])
        d["product_url"]="https://www.redbubble.com/art"
        self.assertEqual(len(campaign_drafts(unify({"status":"unavailable","products":[]},[d]))),1)
