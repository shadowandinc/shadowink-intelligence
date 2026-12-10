"""Editorial enrichment. Model candidates never become verified product facts."""
from cloud.visual_intelligence import analyze
from seo_engine import generate_drafts

TONES = {"dark": ("dark palette", "paleta escura"), "light": ("light palette", "paleta clara"), "mid-tone": ("mid-tone palette", "paleta intermediária")}
SUBJECTS = {"a rose or flower": ("floral art", "arte floral"), "a bird": ("bird illustration", "ilustração de ave"), "an anatomical heart": ("anatomical heart", "coração anatômico"), "a gothic building": ("gothic architecture", "arquitetura gótica"), "a landscape": ("landscape art", "arte de paisagem")}
STYLES = {"gothic illustration": ("gothic illustration", "ilustração gótica"), "dark academia artwork": ("dark academia", "dark academia"), "botanical illustration": ("botanical illustration", "ilustração botânica"), "minimalist artwork": ("minimalist art", "arte minimalista"), "vintage engraving": ("vintage engraving", "gravura vintage")}

def enrich(row, path, model_path=None):
    visual = analyze(path)
    semantic = None
    if model_path:
        from cloud.semantic_vision import classify
        semantic = classify(path, model_path)
    base = generate_drafts(row)["drafts"]
    pairs = [TONES[visual["tone"]]]
    if semantic:
        for group, mapping in (("subjects", SUBJECTS), ("styles", STYLES)):
            for candidate in semantic["candidates"].get(group, [])[:1]:
                if candidate["label"] in mapping:
                    pairs.append(mapping[candidate["label"]])
    drafts = {}
    for i, lang in enumerate(("en", "pt")):
        existing = base.get(lang, {})
        tags = list(dict.fromkeys(existing.get("keywords", []) + [p[i] for p in pairs]))
        drafts[lang] = {
            "title": existing.get("title") or row["title"],
            "description": existing.get("description") or ("Discover artwork by Shadow&Ink." if lang=="en" else "Conheça a arte da Shadow&Ink."),
            "keyword_candidates": tags,
            "requires_editorial_review": True,
            "requires_translation_review": lang=="pt",
        }
    return {"design_id":row["design_id"],"visual":visual,"semantic":semantic,
            "drafts":drafts,"keyword_metrics":None,"status":"pending_review","publish_allowed":False}
