# Scout - a coach-facing VALORANT scouting tool

Built for the Cloud9 x JetBrains "Sky's The Limit" 2026 hackathon, Category 1 (VALORANT tactical
scouting, utility placement and Operator profiling).

A coach picks an opponent, a map and a side, and the app answers three questions with numbers behind
them: where that team actually puts its utility, where its Operator holds angles, and what the sample
size is for every claim it makes. It draws the answers on the map in the game's own callout names.

## What it computes

From 857 professional VALORANT series (GRID event feed, 2025 and 2026 seasons): 1,508,770 ability
casts and 319,237 kills, extracted in one pass over the feed.

| Output | Count | What it is |
|---|---|---|
| Teams | 176 | every team in the feed |
| Maps | 13 | all competitive maps, each with its callouts anchored |
| Utility setups | 5,670 | per team, map, side and utility class: cluster centroids, spread, share of casts |
| Operator profiles | 1,616 | per team, map, side and player: kills, opening duels, hold positions |
| Kill-stat blocks | 2,354 | per team, map and side: kills by weapon, opening kills |
| Rounds observed | 2,355 | rounds behind each team/map/side block, shown in the UI as the sample size |

Every number in the interface is a count over rounds actually present in the feed. Nothing is modelled
or estimated: where the sample is thin, the UI shows the small n instead of hiding it.

## Run it locally

The GRID data is licensed for this hackathon only and is not in this repository (see
`docs/DATA-LICENSE-NOTES.md`). Clone it separately, next to this project:

```bash
git clone https://github.com/cloud9esports/stl-hackathon-2026-grid-starter.git
pip install -r requirements.txt
STL_DATA_DIR=./stl-hackathon-2026-grid-starter ./run.sh
```

`run.sh` fetches the map art, runs one extraction pass (about 100 seconds), builds an aggregate from
whatever is in so far, and serves the app on <http://localhost:8000/> - usable within about two
minutes. The rest of the feed keeps extracting in the background (log in `.work/raw/build.log`) and the
aggregate is rebuilt when it lands, so a reload gives you the full dataset. The header states which it
is: "building: 223 of 857 series - reload for more", or "built on all 857 series".

Timing, measured on a clean clone: about **25 minutes** in total. Two passes stream all 857 series -
casts and kills 14 minutes, spike plants 8.5 minutes - then the transform fit 1.5 minutes, the
aggregate 18 seconds and the callout anchoring 1.5 seconds. Re-runs are fast: both passes resume from a
done-list and skip series already processed. Every derived file lands in `web/data/`, which `.gitignore` excludes, so a
local build cannot be committed by accident.

Map images (`web/assets/maps/<map>.png`, Riot game assets used here as a fan project) and
`web/data/transforms.json` are included, because the app cannot draw a map without them. Callout names
are not: `pipeline/callouts.py` regenerates `web/data/callouts.json` by matching the site zones drawn on
each image to the callouts named "Site".

## How it works

```
GRID starter repo (not committed)
  val/events_<id>_grid.jsonl.zst ─┐
  val-ability-supplements/        ├─► pipeline/extract.py      ─► raw/casts.jsonl, raw/kills.jsonl
  meta/*.csv                      ┘   pipeline/extract_plants.py ─► raw/plants.jsonl
                                          │
                                          ▼
                                   pipeline/aggregate.py  ─► web/data/scout.json
                                   pipeline/callouts.py   ─► web/data/callouts.json
                                          │
                                          ▼
                                   web/  (static app, no server-side code)
```

- Coordinates: GRID world space is mapped to each map image with a rotation plus a per-map affine,
  fitted once per map (`pipeline/calib_orient.py`) against cast positions. All 13 maps are fitted.
- Utility: each ability cast is classified into a utility class (placeable, recon, smoke, stall, flash,
  damage), then clustered per team, map and side. Clusters are labelled with the nearest callout.
- Operator: weapon possession and kill position per player, with opening-duel counts, so a coach can see
  whether a player holds aggressive forward angles or passive ones.
- Honesty: the brief the app writes names the callout, the share and the n behind it. If a team has four
  rounds on a map, the app says four.

## JetBrains tooling

JetBrains PyCharm Community 2025.3 was used for its code inspections over the pipeline, run headlessly
with `bin/inspect.sh`. It found a real defect - `kmeans()` returned a local variable unbound when
`iters <= 0` - which is fixed, and the re-run confirms it. Reports and the exact command are in
`docs/pycharm-inspection/`, with the before and after runs side by side.

## Limits

- Landing locations of utility are inferred from cast position and aim, not from GRID (GRID does not
  provide landing points). Clusters show where casts happen, which is a close proxy for placeable
  utility and a looser one for thrown utility.
- Callouts are anchored automatically; 12 of 13 maps fit, Fracture has only one plant zone detected and
  is left out of the callout labels.
- The app is a static site over a prebuilt aggregate; it is not a live query engine over the feed.
