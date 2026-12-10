"""Manual, provenance-aware campaign measurements in SQLite."""
from publishing_engine import utc
from datetime import datetime, timezone

COUNTS = ("views", "reach", "engagements", "clicks", "sales")
MONEY = ("artist_margin_cents", "campaign_cost_cents")

def initialize(db):
    db.execute("""CREATE TABLE IF NOT EXISTS performance (
        publication_id TEXT NOT NULL, period_start TEXT NOT NULL,
        period_end TEXT NOT NULL, source TEXT NOT NULL, currency TEXT NOT NULL,
        views INTEGER, reach INTEGER, engagements INTEGER, clicks INTEGER,
        sales INTEGER, artist_margin_cents INTEGER, campaign_cost_cents INTEGER,
        PRIMARY KEY(publication_id,period_start,period_end))""")
    db.commit()

def record(db, publication_id, start, end, source, currency, **metrics):
    start, end = utc(start), utc(end)
    if start >= end or end > datetime.now(timezone.utc).isoformat():
        raise ValueError("Invalid observation period")
    if not source.strip() or currency not in ("BRL", "USD"):
        raise ValueError("Source and supported currency required")
    if set(metrics) - set(COUNTS + MONEY):
        raise ValueError("Unknown metric")
    values = [metrics.get(k) for k in COUNTS + MONEY]
    for k, v in zip(COUNTS + MONEY, values):
        if v is not None and (type(v) is not int or (v < 0 and k != "artist_margin_cents")):
            raise ValueError("Invalid metric: " + k)
    if all(v is None for v in values):
        raise ValueError("At least one observation required")
    with db:
        row = db.execute("SELECT status FROM publications WHERE id=?", (publication_id,)).fetchone()
        if not row or row[0] != "published_manual":
            raise ValueError("Recorded publication required")
        db.execute("INSERT INTO performance VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                   (publication_id,start,end,source,currency,*values))

def ratio(n, d):
    return n / d if n is not None and d is not None and d > 0 else None

def summarize(row):
    row = dict(row)
    margin, cost = row["artist_margin_cents"], row["campaign_cost_cents"]
    profit = margin - cost if margin is not None and cost is not None else None
    return {**row, "engagements_per_reached_account": ratio(row["engagements"],row["reach"]),
            "clicks_per_view": ratio(row["clicks"],row["views"]),
            "sales_per_click": ratio(row["sales"],row["clicks"]),
            "net_contribution_cents": profit, "roi": ratio(profit,cost)}

def report(db, publication_id):
    return [summarize(r) for r in db.execute(
        "SELECT * FROM performance WHERE publication_id=? ORDER BY period_end,period_start",
        (publication_id,))]
