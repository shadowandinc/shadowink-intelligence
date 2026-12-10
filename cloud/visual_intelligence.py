"""Offline visual measurements; no semantic recognition or invented market evidence."""
from collections import Counter
from pathlib import Path
import json
import sys
from PIL import Image

def analyze(path):
    with Image.open(path) as source:
        width, height = source.size
        if width * height > 40_000_000:
            raise ValueError("Image exceeds pixel limit")
        image = source.convert("RGBA")
        image.thumbnail((128,128))
        pixels = [(r,g,b) for r,g,b,a in image.getdata() if a >= 128]
    if not pixels:
        raise ValueError("No opaque pixels")
    bins = Counter(tuple(min(255,(v//32)*32+16) for v in p) for p in pixels)
    luminance = sum(.2126*r+.7152*g+.0722*b for r,g,b in pixels)/len(pixels)
    saturation = sum((max(p)-min(p))/max(1,max(p)) for p in pixels)/len(pixels)
    tone = "dark" if luminance < 85 else "light" if luminance > 170 else "mid-tone"
    return {
        "width":width,"height":height,
        "orientation":"square" if width==height else "portrait" if height>width else "landscape",
        "palette":[{"hex":"#%02x%02x%02x"%rgb,"share":round(n/len(pixels),4)} for rgb,n in bins.most_common(5)],
        "mean_luminance":round(luminance,2),"mean_saturation":round(saturation,3),
        "tone":tone,"suggested_tags":[tone+" palette","muted colors" if saturation<.35 else "colorful artwork"],
        "status":"pending_review","semantic_recognition":False,"publish_allowed":False
    }

if __name__=="__main__":
    print(json.dumps(analyze(Path(sys.argv[1])),indent=2))
