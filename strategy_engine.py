"""Organic campaign proposals; no publishing or spending."""
import json
from urllib.parse import urlparse
from market_intelligence import ROOT, load_evidence, build_queue
from redbubble_catalog import load_catalog

def strategies(designs, evidence):
    queue = build_queue(designs, evidence)
    results = []
    for design in designs:
        url = urlparse(design.get("product_url", ""))
        if design["status"] != "verified" or url.scheme != "https" or not url.hostname or not (url.hostname == "redbubble.com" or url.hostname.endswith(".redbubble.com")):
            results.append({"design_id": design["design_id"], "status": "catalog_review_required"})
            continue
        for country, language in (("BR", "pt"), ("US", "en")):
            terms = [r for r in queue if design["design_id"] in r["design_ids"] and r["country"] == country]
            if not terms:
                results.append({"design_id": design["design_id"], "country": country, "status": "theme_review_required"})
                continue
            best = next((r for r in terms if r["priority"] is not None), None)
            results.append({
                "design_id": design["design_id"], "country": country, "language": language,
                "status": "pending_review", "basis": "search_evidence" if best else "exploratory",
                "keyword": best["keyword"] if best else None,
                "priority": best["priority"] if best else None,
                "audience_hypothesis": "People interested in gothic artwork",
                "channels": ["instagram_reels", "pinterest"],
                "hypothesis": "Showing verified artwork may increase qualified product visits",
                "destination": design["product_url"], "budget_cents": 0,
                "measurement": {"primary": "outbound_clicks", "secondary": "attributed_sales",
                                "window_days": 7, "baseline_required": True},
                "publish_allowed": False
            })
    return results

if __name__ == "__main__":
    designs = load_catalog(ROOT / "data/redbubble/designs.csv")
    evidence = load_evidence(ROOT / "data/market/keywords.csv")
    print(json.dumps(strategies(designs, evidence), ensure_ascii=False, indent=2))
