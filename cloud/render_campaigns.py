import json
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request
import os
import textwrap
import hashlib

def local_asset(item_id):
    if not item_id.startswith("rb:"):
        return None
    root = Path(os.environ.get("CAMPAIGN_ASSET_DIR", "private-assets"))
    index = root / "index.json"
    if not index.is_file():
        return None
    digest = json.loads(index.read_text()).get(item_id[3:] if item_id[3:].startswith("si:") else "redbubble:" + item_id[3:])
    if not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        return None
    path = root / digest
    if not path.is_file() or path.stat().st_size > 10*1024*1024:
        return None
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Asset integrity mismatch")
    return data


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def allowed(url, hosts):
    try:
        p = urlsplit(url)
        return p.scheme == "https" and p.hostname in hosts and not p.username and not p.password and p.port in (None, 443)
    except ValueError:
        return False

def original_score(path):
    """Original synthesized ambient score; no external recordings."""
    import math
    import wave
    from array import array
    rate = 44100
    samples = array("h")
    chords = [(110,130.81,164.81),(87.31,130.81,174.61),(98,146.83,196)]
    for i in range(rate*12):
        t = i/rate
        value = 0.0
        for j, chord in enumerate(chords):
            u = t-j*4
            if -0.5 < u < 4.5:
                env = max(0,min(1,(u+0.5)/1.2,(4.5-u)/1.2))
                for k, hz in enumerate(chord):
                    value += env*(0.045*math.sin(2*math.pi*hz*t+0.12*math.sin(2*math.pi*0.3*t+k))+0.012*math.sin(4*math.pi*hz*t))
        envelope = max(0,min(1,t/0.8,(12-t)/1.2))
        samples.append(int(32767*value*envelope))
    import sys
    if sys.byteorder != "little":
        samples.byteswap()
    with wave.open(str(path),"wb") as w:
        w.setparams((1,2,rate,0,"NONE","not compressed"))
        w.writeframes(samples.tobytes())

def campaign_variants(draft):
    base = [scene["overlay"] for scene in draft["scenes"][:3]]
    rose = draft["item_id"] == "rb:rb-181685227"
    return [
        ("emotional", ["Even in darkness...", "Beauty still blooms.", "SHADOW&INK\nDiscover the collection."] if rose else base),
        ("aesthetic", ["A rose in the shadows.", "Quiet beauty. Dark elegance.", "SHADOW&INK\nExplore the artwork."] if rose else ["Art beyond the ordinary.", "Discover the details.", "SHADOW&INK\nExplore the artwork."]),
        ("commercial", ["For lovers of dark art.", "Find your next favorite design.", "SHADOW&INK\nShop on Redbubble."]),
    ]

def main():
    report = json.loads(Path("cloud/dashboard.generated.json").read_text())
    hosts = set(os.environ.get("CAMPAIGN_IMAGE_HOSTS", "umapenca.com").lower().split(","))
    hosts = {h.strip() for h in hosts if h.strip()}
    out = Path("campaign-videos")
    out.mkdir(exist_ok=True)
    manifest = []
    products = report["uma_penca"]["products"]
    diagnostics = {"catalog_status": report["uma_penca"]["status"], "product_count": len(products), "creative_count": len(report["creatives"]), "image_hosts": sorted({urlsplit(d["image_url"]).hostname for d in report["creatives"] if d.get("image_url")}), "allowed_hosts": sorted(hosts)}
    print(json.dumps(diagnostics, ensure_ascii=False))
    jobs = [(draft, variant, overlays) for draft in report["creatives"][:5] for variant, overlays in campaign_variants(draft)]
    for i, (draft, variant, overlays) in enumerate(jobs):
        url = draft.get("image_url")
        entry = {"item_id": draft["item_id"], "status": "image_review_required", "variant": variant, "overlays": overlays}
        manifest.append(entry)
        try:
            local = local_asset(draft["item_id"])
        except (ValueError, OSError):
            entry["reason"] = "invalid_private_asset"
            continue
        if local is None and (not url or not allowed(url, hosts)):
            entry["reason"] = "missing_image" if not url else "host_not_allowed"
            continue
        try:
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                if local is not None:
                    data = local
                    entry["asset_source"] = "private_library"
                else:
                    with build_opener(NoRedirect()).open(Request(url, headers={"User-Agent":"ShadowInk/1.0"}), timeout=20) as response:
                        if response.headers.get_content_type() not in {"image/jpeg","image/png","image/webp"}:
                            raise ValueError("Unsupported image")
                        data = response.read(10*1024*1024+1)
                if len(data)>10*1024*1024:
                    raise ValueError("Oversized image")
                image = root/"image"
                image.write_bytes(data)
                import unicodedata
                filters = ["[0:v]split=2[bg][art]",
                    "[bg]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,gblur=sigma=35,eq=brightness=-0.32:saturation=0.7[back]",
                    "[art]scale=960:1240:force_original_aspect_ratio=decrease,pad=960:1240:(ow-iw)/2:(oh-ih)/2:color=0x17151b,setsar=1,scale=1920:2480,zoompan=z='1+0.035*on/359':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s=960x1240:fps=30[front]",
                    "[back][front]overlay=60:190,setsar=1"]
                for n, overlay in enumerate(overlays):
                    clean = "".join(ch if ch.isprintable() or ch=="\n" else " " for ch in unicodedata.normalize("NFKC",overlay))
                    clean = clean.encode("ascii","replace").decode("ascii") if draft["item_id"]=="rb:rb-181685227" else clean
                    (root/f"text{n}").write_text("\n".join(textwrap.fill(line,26) for line in clean[:120].splitlines()),encoding="utf-8")
                    start,end=n*4,(n+1)*4
                    filters[-1] += f",drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf:textfile=text{n}:expansion=none:fontsize=52:fontcolor=0xf4eee6:line_spacing=15:x=(w-tw)/2:y=1530+(220-th)/2:alpha='max(0,min(1,min((t-{start})/0.5,({end}-t)/0.5)))'"
                filters[-1] += ",fade=t=in:st=0:d=0.4,fade=t=out:st=11.6:d=0.4[v]"
                score = root/"score.wav"
                original_score(score)
                target = out/f"campaign-{i+1}.mp4"
                subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-filter_complex_threads","1","-protocol_whitelist","file","-loop","1","-framerate","30","-i",str(image),"-i",str(score),"-filter_complex",";".join(filters),"-map","[v]","-map","1:a:0","-t","12","-r","30","-c:a","aac","-b:a","128k","-c:v","libx264","-preset","fast","-crf","20","-pix_fmt","yuv420p","-movflags","+faststart",str(target.resolve())],cwd=root,check=True,timeout=240)
                if not target.is_file() or target.stat().st_size < 1024:
                    raise ValueError("Invalid output")
                entry.update(status="rendered_pending_review",file=target.name)
        except Exception as exc:
            entry.update(status="render_failed",error=type(exc).__name__)
            (out/f"campaign-{i+1}.mp4").unlink(missing_ok=True)
    (out/"manifest.json").write_text(json.dumps({"diagnostics": diagnostics, "campaigns": manifest},ensure_ascii=False,indent=2))
    count = sum(e["status"] == "rendered_pending_review" for e in manifest)
    print(f"Rendered videos: {count}")
    if not count:
        raise SystemExit("No videos produced; inspect diagnostics and manifest.")

if __name__ == "__main__":
    main()
