"""Organic experiments; hypotheses are not measured performance."""
from hashlib import sha256

def experiments(campaigns):
    results = []
    for c in campaigns:
        if c.get("status") != "pending_review":
            continue
        for channel in c["channels"]:
            for variant in ("emotional", "aesthetic", "commercial"):
                key = "|".join((c["design_id"], c["country"], channel, variant))
                results.append({
                    "experiment_id": sha256(key.encode()).hexdigest()[:24],
                    "design_id": c["design_id"], "country": c["country"],
                    "language": c["language"], "channel": channel, "variant": variant,
                    "keyword": c["keyword"], "basis": c["basis"],
                    "audience_hypothesis": c["audience_hypothesis"],
                    "destination": c["destination"], "window_days": 7,
                    "primary_metric": "outbound_clicks", "budget_cents": 0,
                    "status": "planned", "metrics": None, "publish_allowed": False,
                    "comparison_rule": "Compare within the same channel, market and observation window."
                })
    return results

def metrics(impressions, clicks, sales=None):
    for n in (impressions, clicks, sales):
        if n is not None and (type(n) is not int or n < 0):
            raise ValueError("Metrics must be nonnegative integers")
    if impressions is None or clicks is None or clicks > impressions:
        raise ValueError("Invalid impression or click counts")
    return {"impressions": impressions, "outbound_clicks": clicks,
            "attributed_sales": sales,
            "ctr_percent": round(100 * clicks / impressions, 2) if impressions else None,
            "conversion_percent": round(100 * sales / clicks, 2) if clicks and sales is not None else None}
