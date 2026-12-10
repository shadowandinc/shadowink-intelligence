import os
import json
import re
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, build_opener
from cloud.render_campaigns import NoRedirect

def main():
    bucket=os.environ.get("ARTWORK_BUCKET_NAME","")
    if not bucket:
        raise RuntimeError("Private bucket required")
    run=os.environ["GITHUB_RUN_ID"]+"-"+os.environ["GITHUB_RUN_ATTEMPT"]
    if not re.fullmatch(r"[0-9]+-[0-9]+",run):
        raise ValueError("Invalid run")
    base="https://api.cloudflare.com/client/v4/accounts/"+quote(os.environ["CLOUDFLARE_ACCOUNT_ID"],safe="")+"/r2/buckets/"+quote(bucket,safe="")+"/objects/"
    root=Path("campaign-videos")
    manifest=json.loads((root/"manifest.json").read_text())
    count=0
    for entry in manifest["campaigns"]:
        if entry["status"]!="rendered_pending_review":
            continue
        name=entry["file"]
        if not re.fullmatch(r"campaign-[0-9]+\.mp4",name):
            raise ValueError("Invalid filename")
        data=(root/name).read_bytes()
        if not 1024<=len(data)<=50*1024*1024:
            raise ValueError("Invalid video size")
        key="campaigns/"+run+"/"+name
        req=Request(base+quote(key,safe="/"),data=data,method="PUT",headers={"Authorization":"Bearer "+os.environ["CLOUDFLARE_API_TOKEN"],"Content-Type":"video/mp4"})
        with build_opener(NoRedirect()).open(req,timeout=90) as response:
            if not 200<=response.status<300:
                raise RuntimeError("Upload failed")
            body=response.read(65536)
            if body and body.startswith(b"{") and not json.loads(body).get("success",True):
                raise RuntimeError("R2 rejected upload")
        count+=1
    print("Private campaign videos stored:",count)

if __name__=="__main__":
    main()
