# GRID / Cloud9 data licence - what we may publish

Source: `LICENSE.md` in cloud9esports/stl-hackathon-2026-grid-starter (proprietary, "All Rights Reserved").

## What it says, in the two places that matter

- Section 1 defines "Data" to include "any dataset derived from them that still contains or allows
  reconstruction of any of that content".
- Section 3(a): "You may not publish, share, sell, rent, lend, upload, mirror, re-host, transmit or
  otherwise make the Data, or any part or derivative of it, available to any third party. This includes
  committing the Data to any public or shared repository, dataset hub, file-sharing service, package
  registry or website."
- Section 4(b): judges and organisers may be shown the Project "including results, statistics, charts
  and other outputs derived from the Data", and the submission may include "only the small excerpts of
  the Data reasonably necessary to demonstrate the Project. Projects should otherwise load the Data from
  this repository rather than bundle it."

## What that means for this project

`web/data/scout.json` (2.4 MB) is an aggregate built from GRID's feed: team utility clusters, operator
hold positions, kill statistics, all keyed to teams, maps and rounds. It is a derivative of the Data.
Publishing it, or serving it from a public site, is redistribution under 3(a).

Therefore:

1. **Do not commit** `web/data/scout.json`, `web/data/callouts.json` (callout anchors are derived from
   the map images shipped with the Data) or any raw GRID file. `.gitignore` covers them.
2. **Do commit** the pipeline, the app, and the documentation. The code is ours (Section 5).
3. The demo video may show the tool's outputs: that is 4(b) "results, statistics, charts".
4. A live demo link must not serve the aggregates publicly. Options are a judge-gated deployment or a
   run-locally route against the starter repo.

## Open question for the organisers

Whether a judge-gated live demo (aggregates served only behind a link given to judges) is acceptable, or
whether they want the run-locally route only. That is worth one email to the hackathon manager before we
deploy anything.
