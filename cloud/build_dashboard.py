import json
from datetime import datetime, timezone
from pathlib import Path
from redbubble_catalog import load_catalog, review_queue
from market_intelligence import load_evidence, build_queue
from seo_engine import generate_drafts
from strategy_engine import strategies

def main():
    root = Path(__file__).resolve().parents[1]
    designs = load_catalog(root / "data/redbubble/designs.csv")
    evidence = load_evidence(root / "data/market/keywords.csv")
    report = {"generated_at": datetime.now(timezone.utc).isoformat(),
              "designs": designs, "review": review_queue(designs),
              "seo": [{"design_id": d["design_id"], **generate_drafts(d)} for d in designs],
              "keywords": build_queue(designs, evidence),
              "campaigns": strategies(designs, evidence)}
    (root / "cloud/dashboard.generated.json").write_text(json.dumps(report, ensure_ascii=False, allow_nan=False), encoding="utf-8")

if __name__ == "__main__":
    main()
