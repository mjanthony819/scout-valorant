# Scout - submission write-up

## The problem

A VALORANT coach preparing for an opponent spends hours scrubbing VODs to answer three questions: where
does this team put its utility, who holds the Operator and from where, and how much evidence is behind
each answer. The data to answer them exists in GRID's event feed, but the feed is a stream of positions
and events, not a coaching answer.

Scout turns the feed into those three answers, on the map, in the game's own callout names, with the
sample size printed next to every claim.

## What it does

Pick an opponent, a map and a side. The app draws utility clusters per class on the map, labelled with the
nearest callout and their share of that team's casts; it overlays the team's Operator kill positions; and
it writes a short brief in plain language that names the callout, the share and the number of rounds
behind it. A per-player table lists each player's Operator kills, opening duels, opening rate, top hold
location and how many distinct spots they use.

Numbers in this build, from 857 series of GRID's 2025-26 VALORANT feed:

| | |
|---|---|
| Series extracted | 857 of 857 |
| Ability casts | 1,508,770 |
| Kills | 319,237 |
| Spike plants (site anchors) | 29,117 |
| Teams | 176 |
| Maps with callouts anchored | 12 of 13 |
| Utility setups | 5,670 |
| Operator profiles | 1,616 |
| Kill-stat blocks | 2,354 |
| Rounds behind the per-team numbers | 2,355 |

## How it works

1. **Extract** (`pipeline/extract.py`, `extract_plants.py`): stream each compressed GRID series once,
   keep ability casts with position and aim, kills with both positions and weapon, and spike plants.
   Resumable: a done-list means a re-run skips finished series.
2. **Calibrate** (`calib_orient.py`): GRID world coordinates do not map to the map images by a simple
   scale. Each map's world-to-pixel transform is fitted once (orientation plus affine) against where
   casts actually happen, and stored. All 13 maps are fitted.
3. **Aggregate** (`aggregate.py`): cluster casts per team, map, side and utility class; compute Operator
   kill positions and opening duels per player; count kills by weapon; count rounds per team, map and
   side so every claim carries its n.
4. **Anchor callouts** (`callouts.py`): match the site zones drawn on each map image to the callouts named
   "Site", solve a similarity transform, and label the rest of the callouts with it. 12 of 13 maps fit;
   Fracture draws only one plant zone and is left unlabelled rather than guessed.
5. **Serve** (`web/`): a static app over the aggregate. No server-side code, no live queries.

## Honesty about the data

- GRID does not publish where an ability lands, only where it was cast and the aim direction. Utility
  clusters are therefore cast positions, which is a close proxy for placeable utility (traps, walls,
  alarms) and a looser one for thrown utility (smokes, flashes). The app says "casts" where it means
  casts.
- Every count in the interface is a count over rounds present in the feed. Where a team has four rounds
  on a map, the brief says four.
- The build is a snapshot, not a live service: the aggregate is rebuilt when the pipeline runs.
- The GRID data is licensed for this hackathon only. It is not in the repository and cannot be; the app
  is run locally against a clone of the starter data (`run.sh`, about 25 minutes on a first run, with a
  usable partial build in the first two minutes).

## JetBrains tooling

JetBrains PyCharm Community 2025.3 (build 253.28294.336) was used for its code inspections over the
pipeline, run headlessly with `bin/inspect.sh` and a saved profile. It reported a real defect, not a
style nit: `kmeans()` in `pipeline/aggregate.py` returned the local `lab` unbound when `iters <= 0`,
which would have raised at runtime. The fix initialises `lab`, guards the early return, and the
confirming re-run reports zero unbound-local findings. Reports and the exact command are in
`docs/pycharm-inspection/`, before and after.

The rest of the build was written with AI coding agents under human direction, which is disclosed here
and in the repository README.

## What a judge can do in two minutes

`STL_DATA_DIR=./stl-hackathon-2026-grid-starter ./run.sh` fetches the map art, runs one extraction pass,
builds an aggregate from what is in so far and serves the app; the header states how much of the feed it
is built on. The rest extracts in the background and the aggregate is rebuilt when it lands.
