"""Create reviewable bilingual storyboards and render local owned artwork."""
import argparse
import json
import subprocess
from pathlib import Path

COPY = {
    "pt": ("A beleza do sombrio", "Conheça a coleção Dark Gothic", "Explore Shadow&Ink"),
    "en": ("Beauty in darkness", "Discover the Dark Gothic collection", "Explore Shadow&Ink"),
}

def storyboard(strategy):
    if strategy.get("status") != "pending_review":
        return {"status": "blocked", "design_id": strategy["design_id"]}
    lang = strategy["language"]
    lines = COPY[lang]
    return {"status": "draft", "design_id": strategy["design_id"],
            "language": lang, "destination": strategy["destination"],
            "width": 1080, "height": 1920, "fps": 30,
            "scenes": [{"seconds": 4, "overlay": line, "asset": "owned_artwork"} for line in lines],
            "caption": " — ".join(lines), "narration": list(lines),
            "requires_review": True, "publish_allowed": False}

def render_preview(artwork, output):
    """Render a silent 12-second artwork preview, without overlays."""
    artwork, output = Path(artwork), Path(output)
    if not artwork.is_file() or artwork.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
        raise ValueError("Supply a local owned artwork image")
    if output.suffix.lower() != ".mp4" or output.exists():
        raise ValueError("Output must be a new MP4")
    output.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-nostdin", "-n", "-loop", "1", "-i", str(artwork.resolve()),
                    "-vf", "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1",
                    "-t", "12", "-r", "30", "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", str(output.resolve())], check=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--artwork", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.artwork and args.output:
        render_preview(args.artwork, args.output)
    elif args.artwork or args.output:
        parser.error("Both artwork and output are required")
    else:
        from strategy_engine import strategies, ROOT, load_catalog, load_evidence
        plans = strategies(load_catalog(ROOT / "data/redbubble/designs.csv"),
                           load_evidence(ROOT / "data/market/keywords.csv"))
        print(json.dumps([storyboard(p) for p in plans], ensure_ascii=False, indent=2))


def creative_drafts(campaigns):
    results = []
    for c in campaigns:
        if c["status"] != "pending_review" or c["publish_allowed"]:
            continue
        br = c["country"] == "BR"
        hook = "Arte que expressa sua identidade." if br else "Art that expresses your identity."
        cta = "Conheça na loja." if br else "Explore the shop."
        results.append(dict(item_id=c["id"], title=c["title"], destination=c["destination"],
            language="pt" if br else "en", caption=f"{hook}\n{c['title']} — Shadow&Ink.\n{cta}",
            hashtags=["#ShadowAndInk", "#ArteAutoral" if br else "#ArtAndDesign"],
            scenes=[dict(seconds=4,overlay=line,asset="owned_artwork") for line in (hook,c["title"],cta)],
            width=1080,height=1920,status="assets_and_review_required",publish_allowed=False))
    return results
