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
