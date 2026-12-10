"""Non-destructive master catalog bootstrap using parameterized D1 queries."""
from urllib.parse import urlsplit

SCHEMA = (
    """CREATE TABLE IF NOT EXISTS experiment_observations (
        experiment_id TEXT NOT NULL, period_start TEXT NOT NULL,
        impressions INTEGER NOT NULL CHECK(impressions >= 0),
        clicks INTEGER NOT NULL CHECK(clicks >= 0 AND clicks <= impressions),
        sales INTEGER CHECK(sales >= 0), updated_at TEXT NOT NULL,
        PRIMARY KEY(experiment_id, period_start))""",
    """CREATE TABLE IF NOT EXISTS campaign_reviews (
        object_key TEXT PRIMARY KEY, status TEXT NOT NULL
        CHECK(status IN ('approved','rejected','revision_requested','pending')),
        updated_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS master_designs (
        id TEXT PRIMARY KEY, title TEXT NOT NULL, collection TEXT NOT NULL,
        description TEXT NOT NULL, review_status TEXT NOT NULL
        CHECK(review_status IN ('verified','needs_review')))""",
    """CREATE TABLE IF NOT EXISTS master_listings (
        platform TEXT NOT NULL, external_id TEXT NOT NULL,
        design_id TEXT NOT NULL REFERENCES master_designs(id),
        destination TEXT NOT NULL, PRIMARY KEY(platform, external_id))""",
    """CREATE TABLE IF NOT EXISTS master_assets (
        sha256 TEXT PRIMARY KEY, design_id TEXT NOT NULL REFERENCES master_designs(id),
        object_key TEXT NOT NULL UNIQUE, mime_type TEXT NOT NULL,
        byte_count INTEGER NOT NULL CHECK(byte_count > 0))""",
    "CREATE INDEX IF NOT EXISTS master_listings_design ON master_listings(design_id)",
    "CREATE INDEX IF NOT EXISTS master_assets_design ON master_assets(design_id)",
)

def bootstrap(query, designs):
    for sql in SCHEMA:
        query(sql)
    for d in designs:
        key = "redbubble:" + d["design_id"]
        query("INSERT OR IGNORE INTO master_designs VALUES (?, ?, ?, ?, ?)",
              [key, d["title"], d["collection"], d["description"], d["status"]])
        if d["status"] != "verified":
            continue
        u = urlsplit(d["product_url"])
        if u.scheme != "https" or u.hostname not in ("www.redbubble.com", "redbubble.com") or u.username or u.password:
            continue
        query("INSERT OR IGNORE INTO master_listings VALUES (?, ?, ?, ?)",
              ["redbubble", d["design_id"], key, d["product_url"]])
