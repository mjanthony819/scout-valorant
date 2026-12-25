#!/usr/bin/env python3
"""Per-map callout anchors in minimap pixel space.

The published world->uv multipliers do not align with these images, so the frame is solved as a
similarity transform (rotation + scale + offset) from the plant zones drawn on each image
(beige areas) matched to the callouts named "Site". All zone<->site assignments are tried and the
one keeping the most callouts on the image wins.
"""
import json, itertools
import numpy as np
from PIL import Image
from scipy import ndimage

from paths import MAPS_JSON, WEB_DATA, WEB_ASSETS
src = json.load(open(MAPS_JSON))["data"]
T = json.load(open(WEB_DATA / "transforms.json"))
out, report = {}, {}
for m in src:
    name = (m.get("displayName") or "").lower()
    if name not in T or not m.get("callouts"): continue
    img = np.array(Image.open(WEB_ASSETS / "maps" / f"{name}.png").convert("RGBA"))
    r, g, b = img[...,0].astype(int), img[...,1].astype(int), img[...,2].astype(int)
    beige = (r > 150) & (g > 140) & (b > 90) & (b < 190) & (r - b > 30)
    lab, n = ndimage.label(beige)
    zones = []
    for i in range(1, n+1):
        size = int((lab == i).sum())
        if size < 300: continue
        cy, cx = ndimage.center_of_mass(beige, lab, i)
        zones.append((size, complex(cx / img.shape[1], cy / img.shape[0])))
    zones.sort(key=lambda z: -z[0])
    zones = [z[1] for z in zones[:max(2, len([c for c in m["callouts"] if c.get("regionName") == "Site"]))]]
    xm, ym, xa, ya = m["xMultiplier"], m["yMultiplier"], m["xScalarToAdd"], m["yScalarToAdd"]
    sites = [c for c in m["callouts"] if c.get("regionName") == "Site"]
    if len(zones) < 2 or len(sites) < 2:
        report[name] = {"zones": len(zones), "sites": len(sites), "fitted": False}; continue
    S = [complex(c["location"]["x"] * xm + xa, c["location"]["y"] * ym + ya) for c in sites]
    best = None
    for perm in itertools.permutations(range(len(sites))):
        Sp = [S[i] for i in perm]
        if abs(Sp[1] - Sp[0]) < 1e-6: continue
        a = (zones[1] - zones[0]) / (Sp[1] - Sp[0])
        b0 = zones[0] - a * Sp[0]
        ok = 0; items = []
        for c in m["callouts"]:
            s = complex(c["location"]["x"] * xm + xa, c["location"]["y"] * ym + ya)
            z = a * s + b0
            if -0.02 <= z.real <= 1.02 and -0.02 <= z.imag <= 1.02:
                ok += 1
                items.append({"name": c.get("regionName"), "region": c.get("superRegionName"),
                              "u": round(float(z.real), 4), "v": round(float(z.imag), 4)})
        if best is None or ok > best[0]:
            best = (ok, items)
    if best and best[0] >= 3:
        out[name] = best[1]
    report[name] = {"zones": len(zones), "sites": len(sites), "fitted": True, "kept": best[0] if best else 0}
json.dump(out, open(WEB_DATA / "callouts.json", "w"), separators=(",", ":"))
print(json.dumps({k: v for k, v in report.items()}))
