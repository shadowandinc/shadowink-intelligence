"""Conservative descriptive learning from comparable campaign windows."""
import json
from collections import defaultdict
from datetime import datetime

def recommendations(db, min_posts=3, min_views=300):
    groups = defaultdict(list)
    seen = set()
    rows = db.execute("""SELECT p.id,p.channel,p.payload,m.* FROM publications p
        JOIN performance m ON p.id=m.publication_id
        WHERE p.status='published_manual'
        ORDER BY m.period_end DESC,m.period_start DESC""")
    for r in rows:
        if r["id"] in seen:
            continue
        duration = datetime.fromisoformat(r["period_end"]) - datetime.fromisoformat(r["period_start"])
        if duration.total_seconds() != 7*86400 or not r["views"] or r["clicks"] is None or r["clicks"] > r["views"]:
            continue
        payload = json.loads(r["payload"])
        if not payload.get("language") or not payload.get("design_id"):
            continue
        seen.add(r["id"])
        groups[(payload["design_id"],payload["language"],r["source"],r["channel"])].append(r)
    result = []
    for (design,language,source,channel), records in sorted(groups.items()):
        views = sum(r["views"] for r in records)
        clicks = sum(r["clicks"] for r in records)
        enough = len(records)>=min_posts and views>=min_views
        result.append({"design_id":design,"language":language,"source":source,"channel":channel,
                       "posts":len(records),"views":views,"clicks":clicks,
                       "clicks_per_view":clicks/views,
                       "status":"eligible_for_comparison" if enough else "insufficient_evidence",
                       "action":"review_matched_experiment" if enough else "collect_more_data",
                       "automatic_changes":False})
    return result
