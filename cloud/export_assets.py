import os
import json
import hashlib
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, build_opener
from cloud.render_campaigns import NoRedirect

def main():
    bucket = os.environ.get("ARTWORK_BUCKET_NAME", "").strip()
    if not bucket:
        print("Private bucket not configured; skipping export.")
        return
    base = "https://api.cloudflare.com/client/v4/accounts/" + quote(os.environ["CLOUDFLARE_ACCOUNT_ID"], safe="")
    opener = build_opener(NoRedirect())
    def request(path, payload=None, limit=12*1024*1024):
        req = Request(base+path, data=None if payload is None else json.dumps(payload).encode(),
            headers={"Authorization":"Bearer "+os.environ["CLOUDFLARE_API_TOKEN"],"Content-Type":"application/json"})
        with opener.open(req, timeout=30) as response:
            data=response.read(limit+1)
        if len(data)>limit:
            raise ValueError("Response too large")
        return data
    def api(path,payload=None):
        data=json.loads(request(path,payload))
        if not data.get("success"):
            raise RuntimeError("Cloudflare API failed")
        return data["result"]
    matches=[d for d in api("/d1/database?name=shadowink-intelligence") if d["name"]=="shadowink-intelligence"]
    if len(matches)!=1:
        raise RuntimeError("Expected one catalog database")
    report=json.loads(Path("cloud/dashboard.generated.json").read_text())
    root=Path("private-assets")
    root.mkdir(exist_ok=True)
    index={}
    for draft in report["creatives"][:5]:
        item=draft["item_id"]
        if not item.startswith("rb:"):
            continue
        design=item[3:] if item[3:].startswith("si:") else "redbubble:"+item[3:]
        result=api("/d1/database/"+matches[0]["uuid"]+"/query",{"sql":"SELECT sha256, object_key, byte_count FROM master_assets WHERE design_id=? ORDER BY sha256 LIMIT 1","params":[design]})
        rows=result[0]["results"]
        if not rows:
            continue
        row=rows[0]
        digest=row["sha256"]
        if len(digest)!=64 or any(c not in "0123456789abcdef" for c in digest) or row["object_key"]!="artworks/"+digest:
            raise ValueError("Invalid asset metadata")
        data=request("/r2/buckets/"+quote(bucket,safe="")+"/objects/"+quote(row["object_key"],safe="/"),limit=10*1024*1024)
        if len(data)!=row["byte_count"] or hashlib.sha256(data).hexdigest()!=digest:
            raise ValueError("Asset integrity mismatch")
        (root/digest).write_bytes(data)
        index[design]=digest
    (root/"index.json").write_text(json.dumps(index))
    print("Private assets exported:",len(index))

if __name__=="__main__":
    main()
