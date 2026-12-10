"""Offline bilingual editorial suggestions, not keyword volume estimates."""
import json
from pathlib import Path
from redbubble_catalog import load_catalog

THEMES = {
    "dark gothic": {
        "en": ("Dark Gothic", ["gothic art", "dark aesthetic", "gothic decor"]),
        "pt": ("Arte Gótica", ["arte gótica", "estética sombria", "decoração gótica"]),
    }
}

def generate_drafts(row):
    theme = THEMES.get(row.get("collection", "").strip().casefold())
    if not theme:
        return {"design_id": row["design_id"], "status": "manual_theme_required", "drafts": {}}
    drafts = {}
    for lang, (label, tags) in theme.items():
        # Do not translate or publish an unconfirmed design name.
        name = row["title"] if lang == "en" and row["status"] == "verified" else ""
        title = f"{name} | {label}" if name else label
        description = (
            "Explore dark gothic artwork from Shadow&Ink." if lang == "en"
            else "Explore a arte de estética gótica da Shadow&Ink."
        )
        drafts[lang] = {"title": title, "description": description,
                        "keywords": list(tags), "requires_editorial_review": True,
                        "requires_design_title": not bool(name)}
    return {"design_id": row["design_id"], "status": "draft",
            "source_status": row["status"], "drafts": drafts,
            "keyword_metrics": None}

if __name__ == "__main__":
    rows = load_catalog(Path(__file__).resolve().parent / "data/redbubble/designs.csv")
    print(json.dumps([generate_drafts(row) for row in rows], ensure_ascii=False, indent=2))
