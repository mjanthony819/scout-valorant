#!/usr/bin/env python3
"""Extract VALORANT ability casts and kills from the GRID hackathon feeds.

Reads ../stl-hackathon-2026-grid-starter (never committed) and writes compact
JSONL records used by the aggregation step. Resumable: keeps a done-list.
"""
import csv, io, json, os, sys, time
from pathlib import Path
import zstandard

ROOT = Path(__file__).resolve().parents[1]           # .../scout
DATA = Path(os.environ.get("STL_DATA_DIR", "/tmp/grid/stl-hackathon-2026-grid-starter"))
OUT = Path(os.environ.get("STL_RAW_DIR", "/tmp/grid/raw"))
OUT.mkdir(parents=True, exist_ok=True)
DONE = OUT / "done.txt"
STATE = OUT / "state.json"

CAST_S = b'"player-used-ability"'
KILL_S = b'"player-killed-player"'
GAME_S = b'"game-started-round"'

def load_done():
    if DONE.exists():
        return set(DONE.read_text().split())
    return set()

def load_state():
    if STATE.exists():
        return json.loads(STATE.read_text())
    return {"maps": {}}

def supplement_map(series_id):
    p = DATA / "val-ability-supplements" / f"{series_id}.jsonl.zst"
    m = {}
    if not p.exists():
        return m
    with zstandard.open(str(p), "rt", encoding="utf-8") as f:
        for line in f:
            try:
                r = json.loads(line)
            except Exception:
                continue
            gid = r.get("grid_event_id")
            if not gid:
                continue
            pos = (r.get("interpolated") or {}).get("position") or (r.get("frame_before") or {}).get("position")
            view = (r.get("interpolated") or {}).get("view") or (r.get("frame_before") or {}).get("view")
            if pos:
                m[gid] = {"x": pos["x"], "y": pos["y"],
                          "vx": (view or {}).get("x"), "vy": (view or {}).get("y"),
                          "q": r.get("quality")}
    return m

def process(series_id, meta, casts_f, kills_f, maps):
    path = DATA / "val" / f"events_{series_id}_grid.jsonl.zst"
    if not path.exists():
        return 0, 0
    supp = supplement_map(series_id)
    cur = None          # dict: game_id, map, bounds, teams{id:name}, players{id:{name,team,char,side}}
    round_no = 0
    round_start = None
    nc = nk = 0
    seen_ids = set()
    dctx = zstandard.ZstdDecompressor()
    with open(path, "rb") as fh, dctx.stream_reader(fh) as rdr:
        f = io.BufferedReader(rdr, buffer_size=1 << 20)
        for raw in f:
            if CAST_S not in raw and KILL_S not in raw and GAME_S not in raw:
                continue
            try:
                env = json.loads(raw)
            except Exception:
                continue
            ts = env.get("occurredAt")
            for e in env.get("events", []):
                t = e.get("type")
                eid = e.get("id")
                if eid is not None:
                    if eid in seen_ids:
                        continue
                    seen_ids.add(eid)
                act = e.get("actor") or {}
                if act.get("type") == "round":
                    rn = (act.get("state") or {}).get("sequenceNumber")
                    if rn:
                        round_no = int(rn)
                        round_start = ts
                if t == "game-started-round":
                    st = e.get("actor", {}).get("state", {})
                    gid = e.get("actor", {}).get("id")
                    mp = st.get("map", {}) or {}
                    teams = {str(tm.get("id")): tm.get("name") for tm in st.get("teams", [])}
                    players = {}
                    for tm in st.get("teams", []):
                        side = tm.get("side")
                        for pl in tm.get("players", []) or []:
                            players[str(pl.get("id"))] = {
                                "name": pl.get("name"),
                                "team": str(tm.get("id")),
                                "char": (pl.get("character") or {}).get("name"),
                                "side": side,
                            }
                    cur = {"game_id": gid, "map": mp.get("name"), "bounds": mp.get("bounds"),
                           "teams": teams, "players": players}
                    if mp.get("name") and mp.get("bounds"):
                        maps[mp["name"]] = mp["bounds"]
                    segs = st.get("segments") or []
                    if segs:
                        round_no = max(int(sg.get("sequenceNumber") or 0) for sg in segs)
                    round_start = ts
                elif t == "player-used-ability" and cur:
                    a = e.get("actor", {})
                    pid = str(a.get("id"))
                    pl = cur["players"].get(pid, {})
                    ab = (e.get("target") or {}).get("id")
                    pos = supp.get(e.get("id"))
                    if not pos:
                        p2 = ((a.get("state") or {}).get("game") or {}).get("position")
                        if not p2:
                            continue
                        pos = {"x": p2["x"], "y": p2["y"], "vx": None, "vy": None, "q": "feed2d"}
                    rec = {"s": series_id, "ev": meta.get("event"), "stage": meta.get("stage"),
                           "g": cur["game_id"], "map": cur["map"], "r": round_no,
                           "t": ts, "rs": round_start, "ab": ab,
                           "slot": (e.get("target") or {}).get("id"),
                           "p": pid, "pn": pl.get("name"), "tm": pl.get("team"),
                           "tn": cur["teams"].get(pl.get("team")), "ch": pl.get("char"),
                           "side": pl.get("side"), "x": pos["x"], "y": pos["y"],
                           "vx": pos.get("vx"), "vy": pos.get("vy"), "q": pos.get("q")}
                    casts_f.write(json.dumps(rec, separators=(",", ":")) + "\n")
                    nc += 1
                elif t == "player-killed-player" and cur:
                    a = e.get("actor", {})
                    tg = e.get("target", {})
                    kp = str(a.get("id")); vp = str(tg.get("id"))
                    kpl = cur["players"].get(kp, {}); vpl = cur["players"].get(vp, {})
                    kpos = ((a.get("state") or {}).get("game") or {}).get("position")
                    vpos = ((tg.get("state") or {}).get("game") or {}).get("position")
                    wk = ((a.get("stateDelta") or {}).get("game") or {}).get("weaponKills") or {}
                    weapon = next(iter(wk), None)
                    fk = ((a.get("stateDelta") or {}).get("game") or {}).get("firstKill")
                    if not (kpos and vpos):
                        continue
                    rec = {"s": series_id, "ev": meta.get("event"), "g": cur["game_id"],
                           "map": cur["map"], "r": round_no, "t": ts, "rs": round_start,
                           "kp": kp, "kpn": kpl.get("name"), "ktm": kpl.get("team"),
                           "ktn": cur["teams"].get(kpl.get("team")), "kch": kpl.get("char"),
                           "kside": kpl.get("side"), "kx": kpos["x"], "ky": kpos["y"],
                           "vp": vp, "vpn": vpl.get("name"), "vtm": vpl.get("team"),
                           "vch": vpl.get("char"), "vside": vpl.get("side"),
                           "vx": vpos["x"], "vy": vpos["y"],
                           "w": weapon, "fk": bool(fk)}
                    kills_f.write(json.dumps(rec, separators=(",", ":")) + "\n")
                    nk += 1
    return nc, nk

def main(budget=100.0):
    done = load_done()
    state = load_state()
    maps = state.get("maps", {})
    rows = list(csv.DictReader(open(DATA / "val" / "series.csv")))
    start = time.time()
    processed = 0
    with open(OUT / "casts.jsonl", "a") as cf, open(OUT / "kills.jsonl", "a") as kf, open(DONE, "a") as df:
        for r in rows:
            sid = r["series_id"]
            if sid in done:
                continue
            if time.time() - start > budget:
                break
            nc, nk = process(sid, r, cf, kf, maps)
            df.write(sid + "\n"); df.flush()
            processed += 1
    state["maps"] = maps
    STATE.write_text(json.dumps(state))
    total = len(load_done())
    print(json.dumps({"processed_now": processed, "total_done": total, "of": len(rows),
                      "casts_lines": sum(1 for _ in open(OUT / "casts.jsonl")) if (OUT/'casts.jsonl').exists() else 0,
                      "kills_lines": sum(1 for _ in open(OUT / "kills.jsonl")) if (OUT/'kills.jsonl').exists() else 0}))

if __name__ == "__main__":
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 100.0)
