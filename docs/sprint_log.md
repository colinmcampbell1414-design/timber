# TIMBER overnight sprint log (2026-11-23 night -> 2026-11-24 morning)

This file is the sprint's memory. If a session restarts: re-read AGENTS.md,
the sprint prompt (pasted by Colin), and this file before doing anything.

Branch: `sprint/2026-11-24` (made from `main` at e92aa98). Nothing is pushed.

---------------------------------------------------------------------------
## Baseline (Block 0, recon, no code changed)

### Which copy is newest
| folder | git? | last change | what it is |
|---|---|---|---|
| `Downloads/timber` (this one) | yes | commit e92aa98, 2026-11-13 22:44 | **newest**: Phase 6 + audit + exe build fix |
| `Downloads/timber-main/timber-main` | no (zip download) | newest file 2026-11-13 07:24 | snapshot at the Phase 7 commit (7159d2a); older |
| `Downloads/terrain-hazard-app` | no | newest file 2026-11-06 11:41 | the original 9-app project; older and separate on purpose |

The current folder is the newest copy. The other two were only looked at (file dates), not changed.

### Git
- `git status`: clean on `main`, up to date with origin/main. Nothing of Colin's was uncommitted, so no "WIP" commit was needed.
- Last commits: e92aa98 (exe build cleanup), d3982e7 (Phase 6 + audit, v1.2.0), 7159d2a (Phase 7), 6f45fde, 23402e6 (TIMBER 1.0).

### Spec files (docs/prompts/)
- Present: phase5_prompt.md, tree_hazard_prompt.md, phase6_validation_prompt.md, phase7_storm_validation_prompt.md.
- The sprint prompt names `full_audit_prompt.md`; that file does not exist. The audit spec is in
  `docs/prompts/audit_prompt.md` (same content as the "full audit"). Decision: treat audit_prompt.md as the
  full audit spec (it is the only audit spec in the repo).

### Python and install
- Project venv: Python 3.12.10 (`.venv`). Also on the machine: Python 3.14.
- This computer: Lenovo 83KS (IdeaPad family), Intel Core Ultra 7 255U, 31.4 GB RAM (about 10 GB free while
  other programs were open). Memory budget used for "too much for a normal laptop": 8 GB peak (decision: many
  student laptops have 8 GB; Colin's has more, but the tool should not need it).
- Fresh venv check: see below (filled in when it finished).

### Tests and audit before the sprint
- pytest: **153 passed, 0 failed, 0 errors** (35 s).
- scripts/audit.py: see below (filled in when it finished).
- docs/requirements_checklist.md (written by the last audit, 2026-11-13 22:00): DONE 46, PARTIAL 0, MISSING 0,
  BROKEN 0, BLOCKED 7 (P3-P9: the seven other Phase 5 apps were moved to ../terrain-hazard-app on purpose).

### Real datasets in data/
All rasters are EPSG:32618 (UTM 18N, meters), nodata -9999, made by ODX 3.8.4 (WebODM).
The flight date is NOT filled in any survey.json. The dates below come from the GeoTIFF `TIFFTAG_DATETIME`
(when WebODM wrote the file) and match the zip names in Downloads (Trotter-Ridge-Court-10-18-2026,
Holly-Ridge-Court-10-20-2026). The flight was that day or a little earlier: **Colin should confirm.**

| folder | date (from file tag) | season (survey.json) | map size | native cell | rasters |
|---|---|---|---|---|---|
| data/forest | 2026-10-18 | autumn color | 555.5 x 543.9 m = 30.2 ha | DTM/DSM 0.10 m, ortho 0.05 m | ortho, DSM, DTM |
| data/forest-large | 2026-10-20 | autumn color | 892.9 x 911.6 m = 81.4 ha | DTM/DSM 0.10 m, ortho 0.05 m | ortho, DSM, DTM |
| data/yard | 2026-10-10 | (no survey.json) | 23.0 x 13.0 m = 0.03 ha | 0.05 m | ortho, DSM, DTM |

Note: data/forest lies almost entirely inside data/forest-large (overlap about 555 x 492 m = 27 ha, 90% of
data/forest). They are two flights of the same woods two days apart.

### results/ before the sprint
| file | real? | what |
|---|---|---|
| results/sensitivity.json | real (data/forest, saved by the app on 2026-11-13) | weight_stability_top20 = 0.706 (target 0.75: would FAIL) |
| results/log_validation.json | real (data/forest) | 25 logs; log_factor_test_p = 4.9e-9; axial test on 19 logs p = 0.77 |
| results/dtm_comparison.json | real (forest vs forest-large) | forest DTM differs from forest-large by +5.4 m under canopy, RMS 8.5 m: suspicious, checked in Block 2 |

None of them has a "source" field yet (added in Block 1). Nothing synthetic was found in results/.
No results/storms, no timing.json, no field check results.

---------------------------------------------------------------------------
## Decisions (one line each)
- D0.1 Audit spec = docs/prompts/audit_prompt.md (full_audit_prompt.md does not exist).
- D0.2 Memory limit for "a normal laptop" = 8 GB peak.
- D0.3 Survey dates taken from the GeoTIFF tags (forest 2026-10-18, forest-large 2026-10-20) until Colin fills
  in survey.json; survey.json files were NOT edited.

---------------------------------------------------------------------------
## Block 1 (PAUSED by Colin at ~1/7 of the sprint to save usage)
Done:
- Fresh venv (Python 3.12) installs requirements.txt cleanly; pytest passes in it (153).
- Baseline audit: AUDIT PASSED (46 DONE, 7 BLOCKED = P3-P9, apps moved to ../terrain-hazard-app).
- New rule 3 guard: save_result / freeze_predictions / save_storm_results need data_source="real"|"synthetic";
  saved as "source"; synthetic is refused inside the project's results/. pool_results is real only if every storm is.
  Design criteria table gets a "data" column; summary.md warns about non-real values.
- New audit row A4 + results_provenance() check; audit_prompt.md added to REQUIRED_FILES.
- 3 old real results files labeled "source": "real".
- 3 new tests; pytest 156 passed.
Next (when resumed):
- Fix found: V3 booklet zips key with sheet row by row; check the key order matches the sheet order
  (it does today: both come from the same shuffled table), then move booklets to timber_ui/booklets.py with tests.
- T1 big-map defaults test; then Blocks 2-6.

## Block 1 (resumed, done)
- Re-verified the DONE rows: the audit maps each to named tests, which all pass. Two rows had weaker evidence than
  their status, now fixed: V3 (booklet had no test) and T1 (big-map defaults had no test).
- New timber_ui/booklets.py (no Streamlit): print-ready booklets, 2 cards per letter page, each card with a blank
  status / height / 7 defect y/n form. Cards are matched to the key BY CODE (before, the booklet zipped key and
  sheet rows; safe today only because both came from the same shuffled table).
- tests/test_booklets.py (3 tests) + test_big_maps_use_the_forest_starting_values.
- Result: pytest 160 passed; audit AUDIT PASSED. Counts before -> after: DONE 46 -> 47 (new A4), BLOCKED 7 -> 7,
  PARTIAL/MISSING/BROKEN 0 -> 0. BLOCKED = P3-P9 (apps moved to ../terrain-hazard-app on purpose, owner decision).

## Block 2: the real forest (done)
Script: `python scripts/run_real_data.py` (each survey in its own process). Reports: results/<survey>/run_report.json
(source: real) and results/<survey>/trees.csv. Pit repair on (10 m), app's default cell size.

| | forest (2026-10-18) | forest-large (2026-10-20) | forest-large at 25 cm (stress) |
|---|---|---|---|
| cell / grid | 25 cm, 2176 x 2222 | 50 cm, 1824 x 1786 | 25 cm, ~3650 x 3570 |
| mapped area (valid cells) | 23.8 ha | 67.3 ha | 67.3 ha |
| prepare survey | 8.5 s | 11.8 s | |
| tree pipeline | 10.1 s | 8.2 s | |
| total / peak memory | 19 s / 1.5 GB | 20 s / 2.8 GB | 65 s / 3.7 GB |
| trees (> 5 m) / per ha | 1921 / 81 | 5595 / 83 | 6147 / 91 |
| height min / median / max | 5.2 / 11.3 / 41.1 m | 5.1 / 10.7 / 41.7 m | |
| hazard median / 90th / max | 17.6 / 36.2 / 74.1 | 17.7 / 39.6 / 70.9 | |
| classes low / moderate / high | 1709 / 192 / 20 | 4793 / 745 / 57 | |
| NaN in any factor/score/direction | 0 | 0 | 0 |
| downed logs found | 29 | 104 | |
| CHM < -0.5 m (ground above surface) | 2.5% of cells | 0.75% | |
| near-flat DTM: under crowns / open | 1.6% / 2.0% | 1.2% / 1.7% | |
| DTM roughness: under crowns / open | 0.22 / 0.17 m | 0.25 / 0.22 m | |

Slowest steps: survey preparation (reading the 0.1 m GeoTIFFs and resampling), then feature detection and the
hazard factors. Nothing crashed, nothing needed tiling. 10 cm cells on forest-large (~81 M cells) were not tried:
memory grows with cells, so that would need far more than 8 GB. **Fix:** the sidebar now warns when a cell size
gives more than 30 million cells and suggests the finest safe size (timber_ui/survey_panel.py).

What the DTM numbers mean, in plain words:
- 2.5% of the forest map has "ground" more than 0.5 m ABOVE the surface. That is impossible, so those cells show
  where WebODM's ground model is wrong (mostly under dense crowns and at the map edges). forest-large is better (0.75%).
- We looked for the tell-tale sign of interpolated ground (flat, featureless DTM under crowns). We did NOT find
  it: the DTM under crowns is not flatter than open ground, it is a bit ROUGHER (0.22 vs 0.17 m). Rough ground under
  trees can mean the "ground" partly follows low vegetation or crown bottoms. That would make the CHM too small
  (trees too short). Only the clinometer heights from the field check can settle it; the leaf-off flight should help.

Sanity flags (warnings, data not changed):
- No tree over 50 m (tallest 41-42 m: believable for Maryland tulip poplars). No NaNs.
- 81-91 trees/ha over 5 m is inside the sanity band 50-1000 (band NEEDS SOURCE) but LOW for a closed forest:
  likely several touching crowns are merged into one "tree". The detection check plots will measure this.
- Classes: 89% low in forest (score mode, limits 35/60). Under the 90% flag, but close.
- **Fall direction: 38-40% of trees get "east" (90 deg) as the most likely direction** while downhill directions
  are spread out. Cause: the downhill bump is scaled by the slope factor, which is 0 below 15 deg, so on gentle
  ground the only non-uniform term left is the wind (from 270 -> fall toward 90). This is how the model was
  designed, not a bug, but a judge will notice; written into judge_questions.md.
- Audit now has A5 (real-data smoke test) and passes: DONE 48, BLOCKED 7.

## Block 3 (in progress; paused by Colin's time limit)
- Done: the downed-log test math was moved into `terrain/validation.downed_log_validation` (the app and scripts use
  the same function; trail logs are left out by default; returns None with fewer than 3 logs). New test. pytest 161 passed. Commit ddf3f94.
- Done (3c): results/timing.json (source real) holds the compute side for forest-large (67.3 ha, 18 s, 50 cm). The
  person-time fields (flight, processing, field) are EMPTY on purpose, so hectares_per_hour = NO DATA YET until
  Colin enters his hours on the Design criteria page. The timing form now opens without crashing on empty hours.
- Decision D3.1: the timing fields stay in HOURS with the app's existing keys (flight / processing / field) instead
  of new "minutes" fields, because the Design criteria page already reads and writes them.
- Next: 3a weight sensitivity on forest-large (25 cm) -> results/sensitivity.json; 3b log test on forest-large
  (104 logs, trail logs left out, with the circularity caveat: logs are only visible under open canopy) ->
  results/log_validation.json; then describe the Design criteria tab state.

## Block 3 (done) — real values, forest-large at 25 cm (6147 trees), `python scripts/real_criteria.py`
| criterion | target | measured (real) | status |
|---|---|---|---|
| weight_stability_top20 | >= 0.75 | **0.54** (11 of the top 20 stay, median of 500 random weight sets, concentration 20, seed 42) | **FAIL** |
| log_factor_test_p | <= 0.05 | **3.6e-13** (86 logs tested of 98 found; 12 on/near trails or roads left out) | pass, but see caution |
| hectares_per_hour | >= 10 | NO DATA YET (compute 18 s for 67.3 ha; Colin's hours empty) | no data |

- Decision D3.2: forest-large at 25 cm is the reference run (the biggest, finest real survey that stays under 8 GB).
  The old forest value (0.706) was replaced; it also failed.
- Weight stability FAILS honestly: the top-20 list depends a lot on the weights. Not tuned to pass (rule 4/5).
- Log test, factor by factor (logs vs 1000 random points): edge exposure 0.88 vs 0.41 (p 9e-14), wetness higher
  (p 0.001), slope LOWER at logs (27 vs 31 deg), canopy LOWER (2.7 vs 3.3 m). Only the open-canopy-related factors
  win, which is exactly what detection bias predicts (logs are only visible where the canopy is open). The p-value is
  real but the criterion is likely circular. Caution sentence saved in log_validation.json; goes in judge_questions.
- Axial test: 78 logs on ground > 5 deg line up across the slope more than chance (R 0.21, Rayleigh p 0.029).
- Design criteria tab now: weight stability FAIL (real), log test pass (real, flagged), the other 10 NO DATA YET
  (field check, detection plots, storm check, timing hours). Audit PASSED (DONE 48, BLOCKED 7).

## Block 4 (done)
- 4a Frozen: `python scripts/freeze_now.py` → results/storms/standing_before_2026_10_20/ (5595 trees, forest-large
  at the app's 50 cm, pit repair 10 m), frozen 2026-11-30 23:51 UTC, fingerprint
  9e99d47eeafaf4d589dc8d815e64fb3407a3eeb01eea22857c03fb2229055e15. Commit f034ef3.
  config/storms.yaml has the placeholder storm "standing_before_2026-10-20" (before_survey forest-large, the rest empty).
  - D4.1 Folder name is storm_slug(name) (dashes become underscores), so the app finds it without new code; the
    notes tell Colin not to rename the entry.
  - D4.2 Frozen at the app's default 50 cm (not 25 cm): the storm check prepares two surveys at once, and 2 x 3.7 GB
    at 25 cm is close to the 8 GB limit.
  - FIX: git's autocrlf had turned the frozen CSV's CRLF into LF inside git, so a fresh checkout would fail the
    SHA-256 check. .gitattributes now marks results/storms/** as -text; files re-stored byte-exact (acc5ec4);
    blob hash = file hash checked.
- 4b Field packet: `python scripts/make_field_packet.py` → results/field_packet_2026-11-30/ (from the FROZEN trees
  via storm.load_frozen). 30 high (hazard 58.6-70.9) + 30 low (0.5-17.6), > 10 m, within 30 m of a trail; 4 check
  plots (12 m, spread by farthest-point sampling, whole circle on the map, chosen without scores). Leak check
  passed (exact blind columns, no forbidden names, blanks empty, 47% high in the first half of the sheet). Key in
  KEEP_HOME/. Cards now use a sharp 10 cm photo (booklets.sharp_view, tested) instead of the 50 cm analysis grid;
  the photo is still soft because WebODM's orthophoto is smeared under canopy.
- 4c Leaf-off: support already existed (season, date from folder name, fusion). New end-to-end test with two
  survey folders on disk. docs/leaf_off_flight_checklist.md: drone model, altitude, overlap, camera angle, flight
  time and WebODM options are UNKNOWN (not recorded anywhere; survey.json fields empty).
- 4d docs/power_analysis.md (scripts/power_analysis.py): Fisher 30+30 has only 29% power at the design target
  (0.20 vs 0.40); ~100 per group for 80%. Storm AUC 0.70: ~15-20 damaged trees for the CI to exclude 0.5 (78-92%).
- Audit PASSED (DONE 48, BLOCKED 7); 18 results files, all real.

## Side task (2026-11-30): TIMBER.exe and the new 2026-11-29 survey
- Colin added data/forest-large_2026-11-29 (dtm.tif, dsm.tif, odm_orthophoto.tif) but TIMBER.exe (portable build in
  dist\TIMBER, from 2026-11-13) only read dist\TIMBER\data, so it never listed the survey.
- Fix: portable.txt may name a "project folder"; TIMBER.exe then uses the project's data, results and config
  (timber.py project_folder; tests/test_launcher.py). build_exe.ps1 now writes that line, builds into build\out and
  copies only TIMBER.exe + _internal, so a rebuild no longer deletes dist\TIMBER's data/results/config/cache
  (PyInstaller's --noconfirm used to empty the whole folder). Exe rebuilt from this branch; checked in the app:
  the Survey list shows forest-large_2026-11-29.
- dist\TIMBER's own files were left untouched (copies of the 3 surveys, its config, and a sensitivity.json
  = 0.785 from the old exe on data/forest).
- Colin had entered "Thanksgiving Day Storm" (2026-11-26..27, BWI, peak gust 25 m/s, mean 11.3 m/s, wind FROM 60)
  in the exe's storms.yaml. D5.0: merged into the project's placeholder entry "standing_before_2026-10-20" (so it
  uses the predictions frozen from forest-large) with after_survey = forest-large_2026-11-29.
  HONEST TIMING: the predictions were frozen 2026-11-30 23:51 UTC, AFTER the storm but BEFORE the after-storm
  survey was in the project (folder created ~01:16 UTC Dec 1); the scoring code is unchanged since 2026-11-13
  (git diff main..HEAD on treefall/apps/survey is empty). The app will warn "frozen after the storm's start";
  present it as "frozen before the damage was looked at", not as a forecast made before the storm.
- Concern for the morning report: the app's Sensitivity box re-saves results/sensitivity.json for WHICHEVER survey
  is open, so the criterion value depends on the last survey viewed.
- FIX (2026-11-30): the Sensitivity box and the Downed-log screen now save to results/*.json ONLY when "Save this as
  the ... result" is clicked, and show which survey/cell size the saved value came from (test:
  test_sensitivity_is_saved_only_when_the_button_is_clicked). The log screen also saves the open-canopy caution
  (validation.LOG_DETECTION_CAUTION, shared with scripts/real_criteria.py). results/sensitivity.json was restored to
  the forest-large 25 cm value (0.54) after the exe had overwritten it with forest's 0.785.
- NEW DATA PROBLEM (audit A5 now FAILS, not caused by the fix): data/forest-large_2026-11-29 is 5 cm native
  (18394 x 17450 cells, 4x forest-large's 10 cm). The smoke test at the app's default cell size peaks at 10.2 GB
  (> 8 GB limit; the full-resolution rasters are read before resampling), finds 8571 trees and 107 "trees" over
  50 m (tallest 351 m: DSM spikes or DTM holes). Next step: read big rasters already shrunk (rasterio out_shape /
  overviews) and look at where the spikes are. Not fixed yet.
- D5.1 (2026-12-01, Colin's decision): the spikes in forest-large_2026-11-29 are most likely from the flight itself
  (Colin: the drone lost connection mid-flight, so some photos are bad). Treat them as a DATA problem, not a TIMBER
  bug: do NOT add spike cleaning to the code for this survey. Memory use (10.2 GB) is fine on Colin's 31 GB laptop,
  so the reader is left unchanged to avoid breaking anything. Audit A5 will keep failing while this survey is in
  data/; that failure is known and accepted. Until it is re-flown or re-processed, do not use this survey for the
  storm check or as a ground model. TIMBER.exe rebuilt 2026-12-01 with the save-button fix; dist data/config/results
  kept, results/sensitivity.json unchanged after opening it.

## 2026-12-04: 3D view and survey comparison (close-to-ground plan, step 1)
- New: terrain/compare.py (shift, ground difference, one-to-one tree matching with shift refinement, heights,
  Spearman / top-N / same group), timber_ui/compare_page.py ("Survey comparison", Data quality), timber_ui/view3d.py
  ("3D view"), analysis_page.starting_params / latest_or_starting_result, tests/test_compare.py (8 tests).
- D6.1: comparison uses only offset + tilt for heights (no local warping, which would hide real height
  differences) and the Tree hazard starting values for BOTH surveys (fair comparison).
- First real run forest-large vs forest logged in docs/accuracy_log.md. Audit: 155 tests pass; only A5 fails
  (the known Nov 29 survey, accepted 2026-12-01).

## 2026-12-05: Errors view (Ground check -> Errors)
- Colin's answers: check all four groups (spikes/holes, coverage, files/setup, results); show and FLAG only
  (no data or score changes); put it inside Ground check, no saved report.
- terrain/faults.py (new) holds the checks; scripts/run_real_data.py now imports its limits, dtm_quality and
  result_warnings (moved, not copied). Survey keeps the pit-repair map (CACHE_VERSION 2: every survey is
  prepared again once); trees get "survey fault" (RESULT_CACHE_VERSION 2).
- D7.1: spike = surface minus a grey opening (narrower than 0.75 m) > 10 m: a real treetop is wider than that,
  a bad photo match is not. 1 s on forest-large at 25 cm. Limits are "chosen" (NEEDS SOURCE where marked).
