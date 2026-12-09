"""Import Meta RSS product feeds without exposing credentials."""
import os
import json
import sqlite3
import argparse
import xml.etree.ElementTree as ET
from decimal import Decimal
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.error import HTTPError, URLError
import ssl
from urllib.parse import urlparse
from .core import Product, plan, serialize

NS = "{http://base.google.com/ns/1.0}"
MAX_BYTES = 20 * 1024 * 1024

def parse_feed(data):
    if len(data) > MAX_BYTES or b"<!DOCTYPE" in data.upper() or b"<!ENTITY" in data.upper():
        raise ValueError("Unsafe or oversized XML")
    root = ET.fromstring(data)
    rows = {}
    for item in root.findall("./channel/item"):
        def get(key):
            return (item.findtext(NS + key) or item.findtext(key) or "").strip()
        price, currency = get("price").split()
        if currency != "BRL":
            raise ValueError("Unsupported currency")
        availability = get("availability").lower().replace("_", " ")
        if availability not in {"in stock", "out of stock", "preorder", "pre order", "available for order", "discontinued", "backorder"}:
            raise ValueError("Unknown availability")
        p = Product(get("id"), get("title"), get("link"), Decimal(price), availability == "in stock")
        if p.id in rows:
            raise ValueError("Duplicate ID")
        rows[p.id] = dict(id=p.id, title=p.title, url=p.url, price=str(p.price),
                          available=p.available, currency=currency, description=get("description"),
                          image_url=get("image_link"), group_id=get("item_group_id"))
    if not rows:
        raise ValueError("Empty or unsupported feed; existing snapshot preserved")
    return rows

def download():
    url = os.environ.get("UMAPENCA_FEED_URL", "")
    if urlparse(url).scheme != "https" or urlparse(url).hostname != "umapenca.com":
        raise ValueError("Missing or invalid feed configuration")
    try:
        request = Request(url, headers={"User-Agent": "ShadowInk-Intelligence/1.0", "Accept": "application/xml, text/xml, application/rss+xml, */*"})
        with urlopen(request, timeout=30) as response:
            return response.read(MAX_BYTES + 1)
    except HTTPError as exc:
        raise RuntimeError(f"Feed download failed: HTTP {exc.code}") from None
    except URLError as exc:
        reason = exc.reason
        category = "TLS certificate" if isinstance(reason, ssl.SSLCertVerificationError) else type(reason).__name__
        raise RuntimeError(f"Feed download failed: {category}") from None
    except Exception as exc:
        raise RuntimeError(f"Feed download failed: {type(exc).__name__}") from None

def sync(db_path, rows):
    if not rows:
        raise ValueError("Empty snapshot")
    with sqlite3.connect(db_path) as db:
        db.execute("CREATE TABLE IF NOT EXISTS products (id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS changes (id TEXT, kind TEXT, recorded_at TEXT DEFAULT CURRENT_TIMESTAMP)")
        old = {k: json.loads(v) for k,v in db.execute("SELECT id,payload FROM products")}
        changes = {"new": sorted(rows.keys()-old.keys()), "removed": sorted(old.keys()-rows.keys()),
                   "updated": sorted(k for k in rows.keys() & old.keys() if rows[k]!=old[k])}
        for kind, ids in changes.items():
            db.executemany("INSERT INTO changes(id,kind) VALUES (?,?)", [(k,kind) for k in ids])
        db.execute("DELETE FROM products")
        db.executemany("INSERT INTO products VALUES (?,?)", [(k,json.dumps(v,ensure_ascii=False)) for k,v in rows.items()])
    return changes

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", type=Path, default=Path("state"))
    parser.add_argument("--limit", type=int, default=10)
    args = parser.parse_args()
    rows = parse_feed(download())
    args.state.mkdir(parents=True, exist_ok=True)
    products = [Product(r["id"],r["title"],r["url"],Decimal(r["price"]),r["available"]) for r in rows.values()]
    campaigns = serialize(plan(products,args.limit))
    changes = sync(args.state/"catalog.sqlite3",rows)
    (args.state/"catalog.json").write_text(json.dumps(list(rows.values()),ensure_ascii=False,indent=2),encoding="utf-8")
    (args.state/"campaigns.json").write_text(json.dumps(campaigns,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({"products":len(rows),"campaigns":len(campaigns),"changes":{k:len(v) for k,v in changes.items()}}))

if __name__ == "__main__":
    main()
