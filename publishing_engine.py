"""Persistent local editorial queue. Never publishes to external services."""
import sqlite3
import hashlib
import json
from datetime import datetime, timezone
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

CHANNELS = {"instagram_reels", "pinterest"}

def connect(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS publications (
        id TEXT PRIMARY KEY, channel TEXT NOT NULL, scheduled_at TEXT NOT NULL,
        payload TEXT NOT NULL, status TEXT NOT NULL, approved_by TEXT,
        published_url TEXT)""")
    return db

def utc(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("Timezone required")
    return dt.astimezone(timezone.utc).isoformat()

def enqueue(db, draft, channel, scheduled_at):
    if draft.get("status") != "draft" or channel not in CHANNELS:
        raise ValueError("Eligible draft and supported channel required")
    url = urlsplit(draft["destination"])
    if url.scheme != "https" or not url.hostname or not (url.hostname == "redbubble.com" or url.hostname.endswith(".redbubble.com")):
        raise ValueError("Invalid destination")
    scheduled = utc(scheduled_at)
    payload = json.dumps(draft, sort_keys=True, ensure_ascii=False)
    ident = hashlib.sha256(json.dumps([channel, scheduled, payload]).encode()).hexdigest()
    with db:
        db.execute("INSERT OR IGNORE INTO publications (id,channel,scheduled_at,payload,status) VALUES (?,?,?,?,?)",
                   (ident, channel, scheduled, payload, "pending_review"))
    return ident

def tracking_link(destination, channel, ident):
    url = urlsplit(destination)
    tags = {"utm_source": channel, "utm_medium": "organic_social", "utm_campaign": ident}
    query = [(k,v) for k,v in parse_qsl(url.query, keep_blank_values=True) if k not in tags]
    return urlunsplit(url._replace(query=urlencode(query + list(tags.items()))))

def approve(db, ident, reviewer):
    if not reviewer.strip():
        raise ValueError("Reviewer required")
    with db:
        cursor = db.execute("UPDATE publications SET status='approved', approved_by=? WHERE id=? AND status='pending_review'", (reviewer, ident))
        if cursor.rowcount != 1:
            raise ValueError("Publication not awaiting review")

def due(db, now):
    rows = db.execute("SELECT * FROM publications WHERE status='approved' AND scheduled_at<=? ORDER BY scheduled_at,id", (utc(now),))
    result = []
    for row in rows:
        item = dict(row)
        item["payload"] = json.loads(item["payload"])
        item["tracking_url"] = tracking_link(item["payload"]["destination"], item["channel"], item["id"])
        result.append(item)
    return result

def record_manual_publication(db, ident, published_url):
    url = urlsplit(published_url)
    if url.scheme != "https" or not url.hostname:
        raise ValueError("Publication URL required")
    with db:
        cursor = db.execute("UPDATE publications SET status='published_manual', published_url=? WHERE id=? AND status='approved'", (published_url, ident))
        if cursor.rowcount != 1:
            raise ValueError("Approved publication required")
