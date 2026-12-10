"""Keep product availability distinct from design verification."""
from urllib.parse import urlparse

def valid_url(value, domain):
    try:
        u = urlparse(value or "")
        return u.scheme == "https" and bool(u.hostname) and (u.hostname == domain or u.hostname.endswith("." + domain))
    except ValueError:
        return False

def unify(uma, designs):
    rows = []
    if uma["status"] == "live":
        for p in uma["products"]:
            ready = p["available"] and any(valid_url(p["url"], d) for d in ("umapenca.com", "shadownink.com"))
            rows.append(dict(id="uma:" + p["id"], platform="uma_penca", title=p["title"], price=p["price"], currency=p["currency"], availability="in_stock" if p["available"] else "not_in_stock", destination=p["url"], status="draft_ready" if ready else "review_required"))
    for d in designs:
        ready = d["status"] == "verified" and valid_url(d["product_url"], "redbubble.com")
        rows.append(dict(id="rb:" + d["design_id"], platform="redbubble", title=d["title"], price=None, currency=None, availability="unknown", destination=d["product_url"], status="draft_ready" if ready else "review_required"))
    return rows

def campaign_drafts(rows):
    return [dict(id=r["id"], title=r["title"], platform=r["platform"], destination=r["destination"], country="BR" if r["platform"]=="uma_penca" else "US", channel="instagram", objective="outbound_clicks", status="pending_review", budget_cents=0, publish_allowed=False) for r in rows if r["status"]=="draft_ready"]
