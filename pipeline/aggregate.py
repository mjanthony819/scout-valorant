#!/usr/bin/env python3
"""Build coach-facing aggregates from the extracted casts and kills.

Output: web/data/scout.json  (aggregates only, no raw rows)
"""
import json, math, collections, os
from pathlib import Path
import numpy as np

from paths import RAW as _RAW, WEB_DATA as _WEB_DATA

RAW = str(_RAW)
OUT = str(_WEB_DATA)
os.makedirs(OUT, exist_ok=True)

UTIL = {  # ability -> utility class for the scouting view
 "toxic-screen":"smoke","sky-smoke":"smoke","dark-cover":"smoke","cloudburst":"smoke","nebula":"smoke",
 "cauldron":"smoke","ruse":"smoke","hazard":"smoke",
 "trapwire":"trap","alarmbot":"trap","turret":"trap","bobba":"trap","seeker":"trap",
 "razorvine":"molly","incendiary":"molly","snakebite":"molly","molly":"molly","hot-hands":"molly","frag-ment":"molly",
 "flashpoint":"flash","blindside":"flash","guiding-light":"flash","curveball":"flash","flash":"flash",
 "recon-bolt":"info","owl-drone":"info","stealth-drone":"info","haunt":"info","prowler":"info",
 "special-delivery":"molly","blast-pack":"mobility","updraft":"mobility","tailwind":"mobility",
 "fault-line":"concuss","arc-rose":"concuss","shear":"wall","barrier-orb":"wall","cosmic-divide":"wall",
 "gravity-well":"concuss","nova-pulse":"concuss","detain":"concuss","slow-orb":"concuss",
}
WEAPON_SNIPE = {"operator","marshal","outlaw","raze-ult","chamber-ult"}

def kmeans(X, k, iters=25, seed=0):
    rng = np.random.default_rng(seed)
    # PyCharm inspection (PyUnboundLocalVariable): with iters <= 0 the loop body never
    # ran and `lab` was returned unbound. Guard it here.
    if len(X) < k or iters <= 0: return None
    C = X[rng.choice(len(X), k, replace=False)]
    lab = None
    for _ in range(iters):
        d = ((X[:,None,:]-C[None,:,:])**2).sum(2)
        lab = d.argmin(1)
        for j in range(k):
            if (lab==j).any(): C[j] = X[lab==j].mean(0)
    if lab is None: return None
    return C, lab

def coverage():
    """How much of the feed this aggregate is built on (progressive mode labels the app with it)."""
    raw = Path(RAW)
    done = raw / "done.txt"
    ids = {line.split()[0] for line in open(done)} if done.exists() else set()
    total = len(list((Path(os.environ.get("STL_DATA_DIR", "/tmp/grid/stl-hackathon-2026-grid-starter")) / "val").glob("events_*_grid.jsonl.zst")))
    return {"series_in": min(len(ids), total), "series_total": total}


def main():
    casts = collections.defaultdict(list)     # (map, side, team, util) -> [(x,y)]
    by_player = collections.defaultdict(list) # (map, side, team, player, util)
    teams = set(); maps = set(); rounds = collections.defaultdict(set)
    with open(f"{RAW}/casts.jsonl") as f:
        for line in f:
            r = json.loads(line)
            ab = r.get("ab"); cls = UTIL.get(ab)
            if not cls or r.get("side") not in ("attacker","defender") or not r.get("tn"): continue
            key = (r["map"], r["side"], r["tn"], cls)
            casts[key].append((r["x"], r["y"]))
            by_player[(r["map"], r["side"], r["tn"], r["pn"], cls)].append((r["x"], r["y"]))
            teams.add(r["tn"]); maps.add(r["map"])
            if r.get("g") and r.get("r") is not None:
                rounds[(r["map"], r["side"], r["tn"])].add((r["g"], r["r"]))

    setups = {}
    for key, pts in casts.items():
        if len(pts) < 40: continue
        X = np.array(pts, dtype=np.float64)
        res = kmeans(X, 4 if len(X) >= 200 else 2)
        if not res: continue
        C, lab = res
        items = []
        for j in range(len(C)):
            m = lab==j
            pts_j = X[m]
            items.append({"x": float(C[j][0]), "y": float(C[j][1]), "share": float(m.mean()),
                          "n": int(m.sum()),
                          "sx": float(pts_j[:,0].std()), "sy": float(pts_j[:,1].std())})
        items.sort(key=lambda d: -d["share"])
        setups[f"{key[0]}|{key[1]}|{key[2]}|{key[3]}"] = items

    # operator / sniper profile: kill spots, opening kills, angle
    snipe = collections.defaultdict(lambda: {"n":0,"fk":0,"spots":[]})
    kills_by_team = collections.defaultdict(lambda: {"n":0,"fk":0,"weapons":collections.Counter()})
    with open(f"{RAW}/kills.jsonl") as f:
        for line in f:
            r = json.loads(line)
            if r.get("kside") not in ("attacker","defender") or not r.get("ktn"): continue
            w = (r.get("w") or "").lower()
            kt = kills_by_team[(r["map"], r["kside"], r["ktn"])]
            kt["n"] += 1; kt["fk"] += 1 if r.get("fk") else 0; kt["weapons"][w] += 1
            if w in WEAPON_SNIPE:
                s = snipe[(r["map"], r["kside"], r["ktn"], r["kpn"])]
                s["n"] += 1; s["fk"] += 1 if r.get("fk") else 0
                if len(s["spots"]) < 4000:
                    s["spots"].append([round(r["kx"],1), round(r["ky"],1), round(r["vx"],1), round(r["vy"],1)])

    op = {}
    for k, v in snipe.items():
        if v["n"] < 3: continue
        X = np.array([[p[0],p[1]] for p in v["spots"]])
        res = kmeans(X, min(3, len(X)), seed=1) if len(X) >= 12 else None
        holds = []
        if res:
            C, lab = res
            for j in range(len(C)):
                m = lab==j
                holds.append({"x": float(C[j][0]), "y": float(C[j][1]), "share": float(m.mean()), "n": int(m.sum())})
            holds.sort(key=lambda d: -d["share"])
        op[f"{k[0]}|{k[1]}|{k[2]}|{k[3]}"] = {"kills": v["n"], "opening": v["fk"], "holds": holds}

    kill_stats = {}
    for k, v in kills_by_team.items():
        top = v["weapons"].most_common(6)
        kill_stats[f"{k[0]}|{k[1]}|{k[2]}"] = {"kills": v["n"], "opening": v["fk"],
                                               "weapons": [{"w": w, "n": n} for w, n in top]}

    rcount = {f"{k[0]}|{k[1]}|{k[2]}": len(v) for k, v in rounds.items()}
    out = {"coverage": coverage(), "teams": sorted(teams), "maps": sorted(maps), "rounds": rcount,
           "setups": setups, "operator": op, "killstats": kill_stats}
    p = f"{OUT}/scout.json"
    json.dump(out, open(p, "w"), separators=(",", ":"))
    print(json.dumps({"coverage": out["coverage"], "teams": len(teams), "maps": len(maps),
                      "setups": len(setups), "operator": len(op), "killstats": len(kill_stats),
                      "bytes": os.path.getsize(p)}))

if __name__ == "__main__":
    main()
