"""Offline Redbubble catalog reader; no marketplace requests."""
import csv
import json
from pathlib import Path

FIELDS = ("design_id", "title", "collection", "product_url", "tags", "description", "status")

def load_catalog(path):
    with open(path, encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not set(FIELDS).issubset(reader.fieldnames or []):
            raise ValueError("Missing catalog columns")
        rows = []
        seen = set()
        for row in reader:
            item = {key: (row.get(key) or "").strip() for key in FIELDS}
            if not item["design_id"] or not item["title"] or item["design_id"] in seen:
                raise ValueError("Missing or duplicate design identity")
            seen.add(item["design_id"])
            if item["status"] not in ("needs_review", "verified"):
                raise ValueError("Invalid review status")
            if item["status"] == "verified" and not item["product_url"].startswith("https://"):
                raise ValueError("Verified designs require an HTTPS product URL")
            item["image_url"] = (row.get("image_url") or "").strip()
            item["platform"] = "redbubble"
            rows.append(item)
        return rows

def review_queue(rows):
    return [{"design_id": row["design_id"], "title": row["title"],
             "missing": [key for key in ("product_url", "tags", "description") if not row[key]],
             "requires_review": row["status"] != "verified"}
            for row in rows]

if __name__ == "__main__":
    path = Path(__file__).resolve().parent / "data/redbubble/designs.csv"
    rows = load_catalog(path)
    print(json.dumps({"platform": "redbubble", "designs": rows,
                      "review_queue": review_queue(rows)}, ensure_ascii=False, indent=2))
