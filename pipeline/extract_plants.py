#!/usr/bin/env python3
"""Extract spike plant positions (for site anchors) from the GRID feeds. Resumable."""
import csv, io, json, os, sys, time
from pathlib import Path
import zstandard

DATA = Path(os.environ.get("STL_DATA_DIR", "/tmp/grid/stl-hackathon-2026-grid-starter"))
OUT = Path(os.environ.get("STL_RAW_DIR", "/tmp/grid/raw"))
DONE = OUT / "plants_done.txt"
PLANT = b'"player-completed-plantBomb"'
GAME = b'"game-started-round"'

def process(sid, meta, f_out, maps):
    path = DATA / "val" / f"events_{sid}_grid.jsonl.zst"
    if not path.exists(): return 0
    cur = None; round_no = 0; n = 0
    dctx = zstandard.ZstdDecompressor()
    with open(path, "rb") as fh, dctx.stream_reader(fh) as rdr:
        f = io.BufferedReader(rdr, buffer_size=1 << 20)
        for raw in f:
            if PLANT not in raw and GAME not in raw: continue
            try: env = json.loads(raw)
            except Exception: continue
            for e in env.get("events", []):
                t = e.get("type"); act = e.get("actor") or {}
                if act.get("type") == "round":
                    rn = (act.get("state") or {}).get("sequenceNumber")
                    if rn: round_no = int(rn)
                if t == "game-started-round":
                    st = act.get("state", {}) or {}
                    mp = st.get("map") or {}
                    teams = {str(tm.get("id")): tm.get("name") for tm in st.get("teams", [])}
                    players = {}
                    for tm in st.get("teams", []):
                        for pl in tm.get("players", []) or []:
                            players[str(pl.get("id"))] = {"name": pl.get("name"), "team": str(tm.get("id"))}
                    cur = {"g": act.get("id"), "map": mp.get("name"), "teams": teams, "players": players}
                    segs = st.get("segments") or []
                    if segs: round_no = max(int(sg.get("sequenceNumber") or 0) for sg in segs)
                elif t == "player-completed-plantBomb" and cur:
                    pid = str(act.get("id"))
                    pl = cur["players"].get(pid, {})
                    pos = ((act.get("state") or {}).get("game") or {}).get("position")
                    if not pos: continue
                    rec = {"s": sid, "ev": meta.get("event"), "g": cur["g"], "map": cur["map"],
                           "r": round_no, "p": pid, "pn": pl.get("name"),
                           "tm": pl.get("team"), "tn": cur["teams"].get(pl.get("team")),
                           "x": pos["x"], "y": pos["y"]}
                    f_out.write(json.dumps(rec, separators=(",", ":")) + "\n"); n += 1
    return n

def main(budget=100.0):
    done = set(DONE.read_text().split()) if DONE.exists() else set()
    rows = list(csv.DictReader(open(DATA / "val" / "series.csv")))
    start = time.time(); processed = 0; found = 0
    with open(OUT / "plants.jsonl", "a") as pf, open(DONE, "a") as df:
        for r in rows:
            sid = r["series_id"]
            if sid in done: continue
            if time.time() - start > budget: break
            found += process(sid, r, pf, {})
            df.write(sid + "\n"); df.flush(); processed += 1
    total = len(set(DONE.read_text().split()))
    print(json.dumps({"processed_now": processed, "total_done": total, "of": len(rows),
                      "plants_lines": sum(1 for _ in open(OUT / "plants.jsonl"))}))

if __name__ == "__main__":
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 100.0)
