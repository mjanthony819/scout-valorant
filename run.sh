#!/usr/bin/env bash
# One command: fetch the map art, build everything from the GRID starter data, serve the app.
#
#   git clone https://github.com/cloud9esports/stl-hackathon-2026-grid-starter.git
#   ./run.sh
#
# The GRID data is licensed for this hackathon only and must never be committed. Every derived
# file lands in web/data/ and .work/, both gitignored, so a local build cannot be committed.
set -euo pipefail

DATA_DIR="${STL_DATA_DIR:-./stl-hackathon-2026-grid-starter}"
export STL_DATA_DIR="$DATA_DIR"
export STL_RAW_DIR="${STL_RAW_DIR:-./.work/raw}"
export STL_MAPS_JSON="${STL_MAPS_JSON:-./.work/maps.json}"
mkdir -p "$STL_RAW_DIR"

if [ ! -d "$DATA_DIR/val" ]; then
  echo "GRID starter data not found at $DATA_DIR" >&2
  echo "Clone it first, next to this project:" >&2
  echo "  git clone https://github.com/cloud9esports/stl-hackathon-2026-grid-starter.git" >&2
  exit 1
fi

echo "[1/6] fetching map art and coordinates"
python3 pipeline/fetch_maps.py

SERIES=$(ls "$DATA_DIR"/val/events_*_grid.jsonl.zst | wc -l)
done_count(){ cat "$STL_RAW_DIR/done.txt" 2>/dev/null | wc -l; }
plants_count(){ cat "$STL_RAW_DIR/plants_done.txt" 2>/dev/null | wc -l; }

build_now(){
  for m in $(python3 -c "import json;print(' '.join(m['displayName'].lower() for m in json.load(open('$STL_MAPS_JSON'))['data']))"); do
    python3 pipeline/calib_orient.py "$m" >/dev/null 2>&1 || true
  done
  (cd pipeline && python3 aggregate.py) | tail -1
  python3 pipeline/callouts.py >/dev/null 2>&1 || true
}

echo "[1/5] fetching map art and coordinates"
python3 pipeline/fetch_maps.py

echo "[2/5] first extraction pass (~100 s)"
python3 pipeline/extract.py | tail -1

echo "[3/5] first build from $(done_count) of $SERIES series"
build_now

echo "[4/5] the rest of the feed is extracting in the background"
echo "      log: $STL_RAW_DIR/build.log - the app gets richer as it lands, reload to pick it up"
(
  while [ "$(done_count)" -lt "$SERIES" ]; do python3 pipeline/extract.py | tail -1; done
  while [ "$(plants_count)" -lt "$SERIES" ]; do python3 pipeline/extract_plants.py | tail -1; done
  build_now
  echo "full build complete: $SERIES of $SERIES series"
) > "$STL_RAW_DIR/build.log" 2>&1 &

echo "[5/5] serving http://localhost:8000/ (Ctrl-C to stop)"
cd web && python3 -m http.server 8000
