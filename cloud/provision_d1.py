"""Provision dedicated storage and save a deployment snapshot."""
import json
import os
from pathlib import Path
import urllib.request

NAME = "shadowink-intelligence"
BASE = "https://api.cloudflare.com/client/v4/accounts/" + os.environ["CLOUDFLARE_ACCOUNT_ID"]
def api(path, payload=None):
    req = urllib.request.Request(BASE + path, data=None if payload is None else json.dumps(payload).encode(),
        headers={"Authorization": "Bearer " + os.environ["CLOUDFLARE_API_TOKEN"], "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as response:
        data = json.load(response)
    if not data.get("success"):
        raise RuntimeError("D1 API operation failed")
    return data

def main():
    page = 1
    matches = []
    while True:
        data = api(f"/d1/database?name={NAME}&page={page}&per_page=100")
        matches.extend(d for d in data["result"] if d["name"] == NAME)
        if page >= data.get("result_info", {}).get("total_pages", 1):
            break
        page += 1
    if len(matches) > 1:
        raise RuntimeError("Ambiguous D1 database")
    db = matches[0] if matches else api("/d1/database", {"name": NAME})["result"]
    uuid = db["uuid"]
    def query(sql, params=None):
        result = api("/d1/database/" + uuid + "/query", {"sql": sql, "params": params or []})
        if not all(r.get("success") for r in result["result"]):
            raise RuntimeError("D1 query failed")
    query("CREATE TABLE IF NOT EXISTS report_snapshots (generated_at TEXT PRIMARY KEY, report_json TEXT NOT NULL)")
    report = Path("cloud/dashboard.generated.json").read_text(encoding="utf-8")
    query("INSERT OR IGNORE INTO report_snapshots (generated_at, report_json) VALUES (?, ?)", [json.loads(report)["generated_at"], report])
    from cloud.master_catalog import bootstrap
    from redbubble_catalog import load_catalog
    bootstrap(query, load_catalog(Path("data/redbubble/designs.csv")))
    with Path("wrangler.generated.toml").open("a") as stream:
        stream.write("\n[[d1_databases]]\nbinding = \"REPORT_DB\"\ndatabase_name = " + json.dumps(NAME) + "\ndatabase_id = " + json.dumps(uuid) + "\n")
    bucket = os.environ.get("ARTWORK_BUCKET_NAME", "").strip()
    if bucket:
        import re
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,61}[a-z0-9]", bucket):
            raise RuntimeError("Invalid R2 bucket name")
        with Path("wrangler.generated.toml").open("a") as stream:
            stream.write("\n[[r2_buckets]]\nbinding = \"ARTWORK_BUCKET\"\nbucket_name = " + json.dumps(bucket) + "\n")
    print("D1 storage ready; report snapshot saved.")

if __name__ == "__main__":
    main()
