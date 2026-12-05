# TIMBER accuracy log (design iterations for the fair)

One entry per change that is meant to make TIMBER more accurate, **including ones that didn't work**.
Every entry has before → after numbers measured on the REAL surveys (never synthetic data), the file or
commit that proves it, and one sentence to say at the fair. Newest at the bottom.

Rule (also in AGENTS.md): any accuracy change is measured before and after, logged here, and committed with
the change.

## Baseline: where accuracy stands before any improvement (2026-11-24 → 2026-11-30)
All numbers from forest-large (flown 2026-10-20, 67.3 ha, autumn color, leaf-on) unless noted.

| what | value | target | evidence |
|---|---|---|---|
| Ground model wrong ("ground" > 0.5 m above the surface) | 0.75% of cells (forest: 2.5%) | lower is better | results/forest-large/run_report.json → dtm_quality |
| Ground roughness under crowns vs open ground | 0.25 vs 0.22 m (forest: 0.22 vs 0.17 m) | equal | same |
| Trees taller than 5 m found per hectare | 83 (forest: 81) | field plots will tell; low for a closed forest (crowns probably merged) | run_report.json → trees_per_ha |
| Tallest tree / median height | 41.7 m / 10.7 m | clinometer check pending | run_report.json → height_m |
| Weight stability of the top 20 | **0.54** (FAILS) | >= 0.75 | results/sensitivity.json (25 cm run) |
| Downed-log factor test | p = 3.6e-13 (likely biased: logs are only seen under open canopy) | <= 0.05 | results/log_validation.json |
| Most likely fall direction = east for | 38% of trees (wind term dominates on gentle ground) | no single direction dominating | run_report.json → fall_direction |
| Tree height RMSE vs clinometer | NO DATA YET | <= 1.5 m | field check (packet in results/field_packet_2026-11-30/) |
| Detection rate in check plots | NO DATA YET | >= 0.80 | detection plots (same packet) |

Fair sentence: "Before any changes, the drone's leaf-on ground model was wrong on about 1-2.5% of the forest and
the top-20 list depended a lot on the weights I picked (only 54% stable), so those are what I set out to improve."

### New survey forest-large_2026-11-29 (after the Thanksgiving Day Storm), first look
- Processed by WebODM at 5 cm (October: 10 cm). Smoke test at the app's default cell size: 8571 trees, ground model
  above the surface on 1.5% of cells (October 0.75%), 107 "trees" taller than 50 m, tallest 351 m: these are
  spikes in the surface model or holes in the ground model, not trees. Must be cleaned before it is compared with
  October (storm check) or used as a leaf-off ground model. Evidence: scripts/audit.py A5 output, 2026-11-30.
- Cause (Colin, 2026-12-01): the drone lost connection mid-flight, so some photos were bad and WebODM built spikes
  from them. Not fixed in TIMBER on purpose: the honest fix is a re-flight (or re-processing without the bad
  photos), not code that hides bad data. This survey is NOT used for the storm check until then.
  Fair sentence: "One after-storm flight lost its connection mid-flight and made 351 m 'trees', so I kept it out of
  the results instead of cleaning it up after the fact."

## Planned improvements (to measure when done)
- Leaf-off ground model (December flight) → expect fewer "ground above surface" cells, taller and more correct
  tree heights. Measure: dtm_quality, height RMSE per DTM source. Checklist: docs/leaf_off_flight_checklist.md.

---------------------------------------------------------------------------
<!-- Template for new entries (copy it):
## YYYY-MM-DD: <short name of the change>
- What changed: ...
- Why: ...
- Before → after (real data, which survey and cell size): ...
- Evidence: <results file> / commit <hash>
- Kept or reverted: ...
- Fair sentence: "..."
-->

## 2026-12-04: New tool: survey comparison (first real check, forest vs forest-large)
- What changed: new **Survey comparison** page (terrain/compare.py) to check one survey against another of the
  same forest, built for the close-to-ground DJI Avata 360 surveys. Also a **3D view**. No score changed.
- Why: to measure how much the results depend on WHICH flight was used (repeatability), and later to check the
  high drone survey against close-to-ground data.
- First real numbers (25 cm cells, starting values, forest-large = reference A, forest = B; the forest survey's
  date is not recorded, so whether it is a separate flight is UNKNOWN; its 2.8 m shift says it was at least
  processed separately):
  - shared area 20.3 ha; sideways shift 2.77 m (no ground control points)
  - ground models after removing offset and tilt: **6.1 m RMS** (90% of cells within 10.4 m); still 5.4 m RMS
    after also removing slow bending in 40 m windows, so it is mostly real disagreement under canopy, not bending.
    Only 1.1% of the area is stable open ground to line them up on (leftover noise there 2.3-3.4 m).
  - trees: 357 found in both of 1964 / 1738 in the shared area (**18%** found again with a 2 m match radius;
    30% at 3 m, 40% at 4 m)
  - matched tree heights: B - A = +0.56 m on average, **6.3 m RMS**
  - risk: Spearman 0.49 between the two surveys' hazard scores; 30% of the top 20 shared; 83% same risk group
- Evidence: Survey comparison page and a script run on 2026-12-04 (same function, compare.compare_surveys);
  not saved to results/ (saving is a button click). Tests: tests/test_compare.py (synthetic known answers).
- Kept or reverted: kept (it is a measuring tool).
- Fair sentence: "When I compared two drone surveys of the same forest, the ground models disagreed by about
  6 meters under the leaves and only 30% of the top-20 riskiest trees were the same, so a leaf-on survey alone isn't
  repeatable enough, which is why I'm adding leaf-off and close-to-ground flights."

## 2026-12-05: New tool: Errors view (Ground check -> Errors) and "survey fault" flags on trees
- What changed: terrain/faults.py finds spikes, "too tall" points, ground above the surface, repaired ground
  pits, coverage gaps, file/setup problems and suspicious results. Trees within 1 m of a fault get a
  "survey fault" note in the tree table and card. NO data or score is changed (flag only, Colin's choice).
- Why: the Nov 29 survey had 351 m "trees"; faults must be visible before results are trusted.
- Real numbers (starting values; cell size = app default per survey):
  | survey (cell) | too tall (>50 m) | surface spikes | ground above surface | pits repaired |
  |---|---|---|---|---|
  | forest (25 cm) | 0 | 56 patches, 0.003% | 2.5% (up to 26 m) | 0.9% |
  | forest-large Oct 20 (50 cm) | 0 | 238 patches, 0.02% | 0.75% (up to 63 m) | 1.4% |
  | forest-large Nov 29 (50 cm) | **2.6%, up to 351 m** | **6317 patches, 1.4%** | 1.5% (up to 325 m) | 2.3% |
  In forest, 95 of 1921 trees are near a fault.
- Evidence: scripts run 2026-12-05 with faults.grid_faults (same function as the view); tests/test_faults.py.
- Kept or reverted: kept (measuring tool).
- Fair sentence: "My errors check shows the flight that lost its connection had about 6,000 spike patches and
  351-meter 'trees', while the good October flight had none over 50 m, so I can tell a bad survey from a good one
  before trusting it."
