"""Offline market evidence ingestion; no paid requests."""
import csv
import json
import math
from datetime import date
from pathlib import Path
from redbubble_catalog import load_catalog
from seo_engine import generate_drafts

ROOT = Path(__file__).resolve().parent
FIELDS = ("keyword", "country", "language", "monthly_volume", "difficulty", "competition", "source", "collected_on")

def key(keyword, country, language):
    return (keyword.strip().casefold(), country.upper(), language.lower())

def load_evidence(path):
    evidence = {}
    with open(path, encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not set(FIELDS).issubset(reader.fieldnames or []):
            raise ValueError("Missing market evidence columns")
        for row in reader:
            row = {f: (row.get(f) or "").strip() for f in FIELDS}
            k = key(row["keyword"], row["country"], row["language"])
            if not all(k) or not row["source"] or k in evidence:
                raise ValueError("Missing provenance or duplicate keyword")
            collected = date.fromisoformat(row["collected_on"])
            if collected > date.today():
                raise ValueError("Future collection date")
            for field, upper in (("monthly_volume", None), ("difficulty", 100), ("competition", 1)):
                value = float(row[field]) if row[field] else None
                if value is not None and (not math.isfinite(value) or value < 0 or (upper is not None and value > upper)):
                    raise ValueError("Invalid metric: " + field)
                if field == "monthly_volume" and value is not None and not value.is_integer():
                    raise ValueError("Volume must be integral")
                row[field] = value
            evidence[k] = row
    return evidence

def score(row, today=None):
    if not row:
        return None
    today = today or date.today()
    age = (today - date.fromisoformat(row["collected_on"])).days
    if not 0 <= age <= 90 or row["monthly_volume"] is None or row["difficulty"] is None:
        return None
    return round(math.log1p(row["monthly_volume"]) * (1 - row["difficulty"] / 100), 3)

def build_queue(designs, evidence):
    queue = {}
    for design in designs:
        for lang, draft in generate_drafts(design)["drafts"].items():
            country = {"pt": "BR", "en": "US"}[lang]
            for keyword in draft["keywords"]:
                k = key(keyword, country, lang)
                if k not in queue:
                    row = evidence.get(k)
                    priority = score(row)
                    queue[k] = {"keyword": keyword, "country": country, "language": lang,
                                "evidence": row, "priority": priority,
                                "status": "scored" if priority is not None else "research_required",
                                "design_ids": []}
                queue[k]["design_ids"].append(design["design_id"])
    return sorted(queue.values(), key=lambda r: (r["priority"] is None, -(r["priority"] or 0), r["keyword"]))

if __name__ == "__main__":
    designs = load_catalog(ROOT / "data/redbubble/designs.csv")
    evidence = load_evidence(ROOT / "data/market/keywords.csv")
    print(json.dumps(build_queue(designs, evidence), ensure_ascii=False, indent=2))
