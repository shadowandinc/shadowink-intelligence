import json
from creative_engine import creative_drafts
from commerce_engine import unify, campaign_drafts
import os
from shadowink.catalog import download, parse_feed
from datetime import datetime, timezone
from pathlib import Path
from redbubble_catalog import load_catalog, review_queue
from market_intelligence import load_evidence, build_queue
from seo_engine import generate_drafts
from strategy_engine import strategies
from advertising_engine import experiments

def uma_penca_snapshot():
    if os.environ.get("CATALOG_MODE", "redbubble") == "redbubble":
        return {"status": "paused", "products": []}
    if not os.environ.get("UMAPENCA_FEED_URL"):
        return {"status": "not_configured", "products": []}
    try:
        rows = parse_feed(download())
        return {"status": "live", "products": list(rows.values())}
    except Exception as exc:
        detail = str(exc) if isinstance(exc, RuntimeError) and str(exc).startswith("Feed download failed: ") else type(exc).__name__
        return {"status": "unavailable", "error": detail, "products": []}

def main():
    root = Path(__file__).resolve().parents[1]
    designs = load_catalog(root / "data/redbubble/designs.csv")
    if os.environ.get("CLOUDFLARE_ACCOUNT_ID") and os.environ.get("CLOUDFLARE_API_TOKEN"):
        from cloud.read_master import merge_master
        designs = merge_master(designs)
    evidence = load_evidence(root / "data/market/keywords.csv")
    report = {"generated_at": datetime.now(timezone.utc).isoformat(),
              "uma_penca": uma_penca_snapshot(), "designs": designs, "review": review_queue(designs),
              "seo": [{"design_id": d["design_id"], **generate_drafts(d)} for d in designs],
              "keywords": build_queue(designs, evidence),
              "campaigns": strategies(designs, evidence)}
    report["advertising_experiments"] = experiments(report["campaigns"])
    report["commerce"] = unify(report["uma_penca"], [d for d in designs if d["platform"] == "redbubble"])
    report["commerce_campaigns"] = campaign_drafts(report["commerce"])
    report["creatives"] = creative_drafts(report["commerce_campaigns"])
    from urllib.parse import urlsplit
    assets = {}
    for p in report["uma_penca"]["products"]:
        url = p.get("image_url", "")
        try:
            parsed = urlsplit(url)
            if parsed.scheme == "https" and parsed.hostname and not parsed.username and not parsed.password:
                assets["uma:" + p["id"]] = url
        except ValueError:
            continue
    for d in designs:
        if d.get("image_url"):
            assets["rb:" + d["design_id"]] = d["image_url"]
    for draft in report["creatives"]:
        draft["image_url"] = assets.get(draft["item_id"])
        draft["asset_status"] = "catalog_image_available" if draft["image_url"] else "manual_asset_required"
    (root / "cloud/dashboard.generated.json").write_text(json.dumps(report, ensure_ascii=False, allow_nan=False), encoding="utf-8")

if __name__ == "__main__":
    main()
