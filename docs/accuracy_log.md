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
