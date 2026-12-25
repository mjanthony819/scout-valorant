#!/usr/bin/env python3
"""Fetch the map images and map metadata the app draws on.

Source: valorant-api.com, the community asset service that mirrors Riot's own map art and
coordinates (Riot does not publish a Data Dragon equivalent for VALORANT). Nothing here is
committed: the images land in web/assets/maps/ and the metadata in maps.json, both ignored.

The published icons are drawn 90 degrees off from the in-game minimap, so each image is rotated
90 degrees clockwise on the way in, which is the orientation the world->pixel transform and the
app both expect.
"""
import json
import os
import sys
import urllib.request
from pathlib import Path

from PIL import Image

MAPS_API = "https://valorant-api.com/v1/maps"
OUT_IMAGES = Path(os.environ.get("STL_WEB_ASSETS", "web/assets")) / "maps"
OUT_JSON = Path(os.environ.get("STL_MAPS_JSON", ".work/maps.json"))


def get(url: str, timeout=60) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "scout-hackathon/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def main() -> int:
    try:
        payload = json.loads(get(MAPS_API))
    except Exception as e:
        print(f"could not reach {MAPS_API}: {e}", file=sys.stderr)
        print("the app needs its map images; re-run when the network is available", file=sys.stderr)
        return 1

    maps = [m for m in payload.get("data", [])
            if m.get("displayIcon") and m.get("xMultiplier") is not None]
    if not maps:
        print("map list came back empty - not writing anything", file=sys.stderr)
        return 1

    OUT_IMAGES.mkdir(parents=True, exist_ok=True)
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)

    kept = []
    for m in maps:
        name = (m.get("displayName") or "").lower()
        if not name:
            continue
        target = OUT_IMAGES / f"{name}.png"
        try:
            raw = get(m["displayIcon"])
            tmp = target.with_suffix(".download")
            tmp.write_bytes(raw)
            with Image.open(tmp) as im:
                im.convert("RGBA").rotate(-90, expand=True).save(target)
            tmp.unlink()
        except Exception as e:
            print(f"{name}: image fetch failed ({e})", file=sys.stderr)
            continue
        kept.append(m)
        print(f"{name}: ok")

    OUT_JSON.write_text(json.dumps({"data": kept}, separators=(",", ":")))
    print(f"{len(kept)} maps -> {OUT_IMAGES} and {OUT_JSON}")
    return 0 if kept else 1


if __name__ == "__main__":
    raise SystemExit(main())
