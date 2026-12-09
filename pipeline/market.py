"""Scan the Roblox Marketplace for makeup items and summarise what sells.

    python -m pipeline.market            # writes docs/data/market.json

Uses the public catalog search API (no login). Asset types: 88 FaceMakeup, 89 LipMakeup, 90 EyeMakeup.
Favourites are used as the popularity signal (sales counts are not public).
"""
from __future__ import annotations

import collections
import datetime as dt
import json
import re
import time
import urllib.parse
import urllib.request

from .common import ROOT

TYPES = {88: "FaceMakeup", 89: "LipMakeup", 90: "EyeMakeup"}
KEYWORDS = ["makeup", "blush", "eyeshadow", "eyeliner", "lipstick", "lip gloss", "freckles", "face paint",
            "kawaii blush", "gyaru", "emo makeup", "goth makeup", "y2k makeup", "douyin", "fairy makeup",
            "glitter", "heart blush", "strawberry makeup", "clown makeup", "vampire makeup",
            "face mark", "face tattoo", "scar", "cyber tribal", "curse mark", "smoke eye", "flame mark", "skull face paint", "splatter"]
STOP = set("the a and with of de dan yang untuk makeup make up lucu cute v2 v3 - | & / ( ) [ ]".split())
OUT = ROOT / "docs" / "data" / "market.json"


def fetch(url, retries=3):
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "orna-makeup-market/1.0", "Accept-Language": "en-US"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode())
        except Exception as e:  # rate limits -> back off
            time.sleep(4 * (i + 1))
            last = e
    raise last


def scan(pages=3):
    items = {}
    for kw in KEYWORDS:
        cursor = ""
        for _ in range(pages):
            q = urllib.parse.urlencode({"Keyword": kw, "SortType": 2, "SortAggregation": 5, "Limit": 120, "Cursor": cursor})
            try:
                j = fetch(f"https://catalog.roblox.com/v2/search/items/details?{q}")
            except Exception as e:
                print("warn:", kw, e)
                break
            for d in j.get("data", []):
                if d.get("assetType") in TYPES:
                    items[d["id"]] = d
            cursor = j.get("nextPageCursor")
            if not cursor:
                break
            time.sleep(1.2)
    return list(items.values())


def summarise(items):
    by = collections.defaultdict(list)
    for d in items:
        by[TYPES[d["assetType"]]].append(d)
    out = {"generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "total": len(items), "types": {}}
    words = collections.Counter()
    creators = collections.Counter()
    prices = collections.Counter()
    for t, arr in by.items():
        arr.sort(key=lambda d: d.get("favoriteCount", 0), reverse=True)
        fav = [d.get("favoriteCount", 0) for d in arr]
        out["types"][t] = {
            "count": len(arr), "favorites_total": int(sum(fav)),
            "favorites_per_item": round(sum(fav) / max(1, len(arr)), 1),
            "top": [{"id": d["id"], "name": d["name"], "creator": d.get("creatorName"), "favorites": d.get("favoriteCount", 0),
                     "price": d.get("price", d.get("lowestPrice"))} for d in arr[:15]],
        }
        for d in arr:
            creators[d.get("creatorName")] += d.get("favoriteCount", 0)
            prices[str(d.get("price", d.get("lowestPrice")))] += 1
            for w in re.findall(r"[a-zA-Z]{3,}", d["name"].lower()):
                if w not in STOP:
                    words[w] += d.get("favoriteCount", 0)
    out["top_creators"] = creators.most_common(12)
    out["price_counts"] = dict(prices.most_common())
    out["hot_words"] = words.most_common(30)
    # supply vs demand: favourites per item -> where competition is thin
    out["opportunity"] = sorted(((t, v["favorites_per_item"], v["count"]) for t, v in out["types"].items()),
                                key=lambda x: -x[1] / max(1, x[2]) ** 0.5)
    return out


def main():
    items = scan()
    if not items:
        print("no items fetched; keeping previous market.json")
        return
    s = summarise(items)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(s, indent=1, ensure_ascii=False))
    print(f"{s['total']} makeup items -> {OUT}")


if __name__ == "__main__":
    main()
