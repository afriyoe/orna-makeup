"""Validate makeup textures + listing data against Roblox rules.

Usage:  python -m pipeline.validate path/to/Layer_ALB.png --region lips --template blocky
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

from .common import MAX_DECALS, REGIONS, load_template

# Brand / IP words that commonly trigger IP takedowns on the Marketplace.
IP_WORDS = [
    "zara", "sanrio", "hello kitty", "kuromi", "my melody", "cinnamoroll", "pompompurin", "chanel", "dior",
    "gucci", "prada", "fenty", "maybelline", "mac cosmetics", "nyx", "sephora", "barbie", "disney",
    "pokemon", "pikachu", "naruto", "sailor moon", "bts", "blackpink", "newjeans", "aespa",
    "stray kids", "taylor swift", "ariana", "billie eilish", "jennie", "jisoo", "marvel",
    "harley quinn", "spiderman", "hatsune", "miku", "genshin", "louis vuitton", "nike", "adidas",
    "squid game", "wednesday addams", "labubu", "sylvanian",
]
NAME_MAX = 50
DESC_MAX = 1000


def check_texture(alb_path, region: str, template: str = "blocky", strict_size: int = 1024):
    t = load_template(template)
    issues, info = [], {}
    im = Image.open(alb_path)
    info["size"] = list(im.size)
    info["mode"] = im.mode
    if im.size[0] > strict_size or im.size[1] > strict_size:
        issues.append(("error", f"Texture {im.size[0]}x{im.size[1]} exceeds the 1K Marketplace limit (max 1024x1024)."))
    elif im.size != (strict_size, strict_size):
        issues.append(("error", f"Texture must be {strict_size}x{strict_size} in the template UV layout (got {im.size})."))
    if im.mode != "RGBA":
        issues.append(("error", "Albedo must be RGBA with transparency (makeup coverage lives in alpha)."))
        return issues, info, None
    a = np.asarray(im.resize((1024, 1024)) if im.size != (1024, 1024) else im)[..., 3]
    allowed = t.masks[region]
    pad = a == 1  # deliberate 1/255 edge pad (keeps RGB through Roblox upload; invisible)
    info["edge_pad_px"] = int(pad.sum())
    vis = a > 1
    info["coverage_px"] = int(vis.sum())
    info["coverage_pct_of_region"] = round(100 * float((vis & allowed).sum()) / max(1, allowed.sum()), 2)
    if not vis.any():
        issues.append(("error", "Layer is empty (fully transparent)."))
    outside = (a > 0) & ~allowed
    info["outside_px"] = int(outside.sum())
    if outside.any():
        issues.append(("error", f"{int(outside.sum())} visible pixels lie outside the {region} region (forbidden zone). Run clean."))
    faint = (a > 1) & (a < 10)
    info["faint_px"] = int(faint.sum())
    if faint.sum() > 0:
        lvl = "error" if (faint & ~ndi.binary_dilation(a >= 10, iterations=2)).sum() > 20 else "warn"
        issues.append((lvl, f"{int(faint.sum())} near-invisible pixels (alpha < 10). Stray low-alpha pixels are a common rejection reason."))
    lab, n = ndi.label(vis)
    if n:
        sizes = ndi.sum(np.ones_like(a), lab, index=np.arange(1, n + 1))
        tiny = int((sizes < 3).sum())
        info["islands"] = int(n)
        if tiny:
            issues.append(("warn", f"{tiny} tiny isolated specks (< 3 px)."))
    # edge distance (how close to the forbidden border)
    d = ndi.distance_transform_edt(allowed)
    if vis.any():
        info["min_edge_distance_px"] = round(float(d[vis].min()), 2)
        if d[vis].min() < 1.0:
            issues.append(("warn", "Paint touches the region border; keep ~2 px margin for safety."))
    # violation overlay for the dashboard
    over = None
    if outside.any() or faint.any():
        base = (t.base * 255).astype(np.uint8).copy()
        over = base
        over[allowed] = (over[allowed] * 0.75 + np.array([40, 120, 255]) * 0.25).astype(np.uint8)
        over[vis & allowed] = (over[vis & allowed] * 0.3 + np.array([60, 220, 90]) * 0.7).astype(np.uint8)
        hot = ndi.binary_dilation(outside | faint, iterations=3)
        over[hot] = [255, 0, 0]
    return issues, info, over


def check_gray(path, label):
    im = Image.open(path)
    issues = []
    if im.mode not in ("L", "RGBA"):
        issues.append(("warn", f"{label} should be grayscale (or RGBA carrying the colour map's alpha), got {im.mode}."))
    if max(im.size) > 1024:
        issues.append(("error", f"{label} exceeds 1024 px."))
    return issues


def check_listing(name: str, description: str = "", price: int | None = None, min_price: int = 30):
    issues = []
    if not name or not name.strip():
        issues.append(("error", "Missing item name."))
    if len(name) > NAME_MAX:
        issues.append(("error", f"Name is {len(name)} chars; keep it ≤ {NAME_MAX}."))
    if len(description) > DESC_MAX:
        issues.append(("error", f"Description is {len(description)} chars; keep it ≤ {DESC_MAX}."))
    text = f"{name} {description}".lower()
    for w in IP_WORDS:
        if re.search(rf"(?<![a-z]){re.escape(w)}(?![a-z])", text):
            issues.append(("warn", f"Possible brand/IP term '{w}' in listing text — risk of IP takedown."))
    if price is not None and price < min_price:
        issues.append(("error", f"Price {price} is below the current makeup price floor (~{min_price} Robux)."))
    return issues


def check_look(layers: list[dict]):
    issues = []
    if len(layers) > MAX_DECALS:
        issues.append(("error", f"{len(layers)} decals; Roblox allows at most {MAX_DECALS} makeup textures."))
    for r in REGIONS:
        pass
    if 0 < len(layers) < 3:
        issues.append(("info", "Fewer than 3 items: fine to sell individually, but a Look/bundle needs at least 3."))
    return issues


def summarize(issues):
    levels = [l for l, _ in issues]
    status = "fail" if "error" in levels else ("warn" if "warn" in levels else "pass")
    return status


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("alb")
    ap.add_argument("--region", required=True, choices=REGIONS)
    ap.add_argument("--template", default="blocky")
    a = ap.parse_args()
    issues, info, _ = check_texture(a.alb, a.region, a.template)
    print(json.dumps({"status": summarize(issues), "issues": issues, "info": info}, indent=2))


if __name__ == "__main__":
    main()
