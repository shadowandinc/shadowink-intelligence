import os
from cloud.provision_d1 import api

def merge_master(seeds):
    matches = [d for d in api("/d1/database?name=shadowink-intelligence")["result"] if d["name"] == "shadowink-intelligence"]
    if not matches:
        return seeds
    if len(matches) != 1:
        raise RuntimeError("Ambiguous catalog database")
    path = "/d1/database/" + matches[0]["uuid"] + "/query"
    def query(sql):
        return api(path, {"sql": sql, "params": []})["result"][0]["results"]
    if not query("SELECT name FROM sqlite_master WHERE type='table' AND name='master_designs'"):
        return seeds
    rows = query("SELECT d.*, l.destination FROM master_designs d LEFT JOIN master_listings l ON l.design_id=d.id AND l.platform='redbubble' AND l.external_id=(SELECT MIN(x.external_id) FROM master_listings x WHERE x.design_id=d.id AND x.platform='redbubble') ORDER BY d.id")
    merged = {d["design_id"]: dict(d) for d in seeds}
    for row in rows:
        key = row["id"].removeprefix("redbubble:")
        item = merged.get(key, {"design_id": key, "tags": "", "image_url": "", "platform": "redbubble" if row["destination"] else "master"})
        item.update(platform="redbubble" if row["destination"] or key in merged else "master", title=row["title"], collection=row["collection"], description=row["description"],
                    product_url=row["destination"] or "", status="verified" if row["review_status"]=="verified" and row["destination"] else "needs_review")
        merged[key] = item
    return list(merged.values())
