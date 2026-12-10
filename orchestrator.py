"""Offline consolidated report; never publishes or spends."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from redbubble_catalog import load_catalog, review_queue
from seo_engine import generate_drafts
from market_intelligence import ROOT, load_evidence, build_queue
from strategy_engine import strategies
from creative_engine import storyboard
from publishing_engine import connect, due
from performance_engine import initialize, report
from adaptive_engine import recommendations

def run(catalog, evidence_path, db):
    designs = load_catalog(catalog)
    evidence = load_evidence(evidence_path)
    initialize(db)
    plans = strategies(designs, evidence)
    now = datetime.now(timezone.utc).isoformat()
    return {
        "generated_at": now,
        "catalog": designs,
        "catalog_review": review_queue(designs),
        "seo": [generate_drafts(d) for d in designs],
        "market": build_queue(designs, evidence),
        "strategies": plans,
        "creative": [storyboard(p) for p in plans],
        "due_publications": due(db, now),
        "performance": {r[0]: report(db,r[0]) for r in db.execute("SELECT id FROM publications WHERE status='published_manual'")},
        "adaptive": recommendations(db),
        "external_actions": False
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", type=Path, default=ROOT/"data/redbubble/designs.csv")
    parser.add_argument("--evidence", type=Path, default=ROOT/"data/market/keywords.csv")
    parser.add_argument("--db", default=":memory:")
    args = parser.parse_args()
    db = connect(args.db)
    try:
        print(json.dumps(run(args.catalog,args.evidence,db),ensure_ascii=False,indent=2))
    finally:
        db.close()

if __name__ == "__main__":
    main()
