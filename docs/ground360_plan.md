# Plan: close-to-ground survey (DJI Avata 360) in TIMBER

Status (2026-12-04): 3D view (timber_ui/view3d.py) and survey comparison (terrain/compare.py,
timber_ui/compare_page.py, tests/test_compare.py) BUILT. Not yet: platform/made_with fields, coverage outline.
No close-to-ground data exists in data/ yet.

The export format agreed with the drone-processing app (SPEC v1, check_export.py) and all coordination with it
live in the private repo https://github.com/colinmcampbell1414-design/timber-avata-bridge (start at issue 1).
TIMBER's reader must follow that SPEC; change it only through that repo.

## What Colin wants (his answers, 2026-12-04)
- Footage: a DJI **Avata 360** flown close to the ground. His friend's app turns the drone data into
  **DSM, DTM and orthophoto** (the same three files WebODM gives).
- Measurements: only what is needed to **check accuracy**. **No new risk factors.**
- Two separate uses:
  1. **Independent risk score**: run the same tree hazard analysis on the close-to-ground survey, with the
     same kind of map view, and a **3D view**.
  2. **Accuracy check**: compare the close-to-ground survey with the high drone survey, kept apart from
     the risk score.

## Design
### 1. The close-to-ground survey is just another survey
- Folder `data/<site>_avata360_YYYY-MM-DD/` with dtm.tif, dsm.tif, orthophoto.tif, plus survey.json with
  new fields: `platform` ("high drone" / "close-to-ground 360") and `made_with` (WebODM / friend's app).
- It goes through the SAME pipeline (terrain/survey.py, Layers, trees app), so the independent risk score
  needs no new scoring code. Its settings, results and the Design criteria stay separate per survey.
- The app shows which survey is open, and a coverage outline: a close-to-ground flight covers less area
  (trails), so cells with no data are masked, never treated as 0.

### 2. 3D view (new, UI only: timber_ui/view3d.py)
- Plotly 3D surface of the DSM (or DTM) with the orthophoto colors draped on it, for a box around a
  chosen tree or area (at most about 400 x 400 cells, so it stays fast).
- Tree tops and fall zones drawn on top. Works for every survey, high or close-to-ground.

### 3. Accuracy check: compare two surveys (new math in terrain/compare.py, screen in timber_ui/)
Reuses terrain/fusion.py (put another raster on the same grid, feet to meters, align by mean offset) and
terrain/accuracy.py (error statistics). Only on the area both surveys cover.
- **Ground model**: DTM difference after removing the mean offset (absolute height is not trusted):
  mean, SD, RMSE, LE90; map of differences; split into open ground vs under crowns.
- **Tree positions**: match trees between surveys (nearest top within a radius, one-to-one).
  Report: trees found in both, only high, only close-to-ground; median position offset.
- **Tree heights**: height difference for matched trees: bias, RMSE, scatter plot with a 1:1 line.
- **Risk agreement**: rank correlation of scores, overlap of the top 20, same/different risk group.
  This says how much the risk result depends on which survey was used. It does NOT change any score.
- Results saved with validation.save_result (`"source": "real"`) to results/survey_comparison.json,
  and every result gets an entry in docs/accuracy_log.md.
- Not a new design criterion yet (the audit checks exactly 12); add one only if Colin decides to.

### 4. Tests (synthetic, tests/ only)
- Two made-up forests with a known height bias, offset and missing trees: the comparison must recover them.
- A survey with a no-data hole: the comparison uses only the shared area.

## Unknowns to settle with a sample from the friend's app (marked UNKNOWN, not guessed)
- File format, CRS and units (must be GeoTIFF in a projected CRS in meters, or convertible).
- Georeferencing: does it line up with the WebODM survey within ~1 m? If not, an alignment step is needed.
- Nodata value, cell size, whether the DTM under trees is real ground.
- Whether the app also gives a point cloud or 3D model (could later give trunk lean and diameter, but
  Colin said no new factors, so out of scope).
- Close-to-ground flights see trunks and lower crowns from the side; the DSM may not reach the true tree
  tops, so heights from it may read LOW. The comparison will show this; it must be said at the fair.

## Order of work
1. 3D view and survey comparison (can be built and tested now; compare forest vs forest-large where they overlap
   as a first real check).
2. platform/made_with fields and coverage masking.
3. Load the first real Avata 360 survey, fill the UNKNOWNs, log results in docs/accuracy_log.md.
4. TIMBER.spec / exe rebuild if any new library is needed (none planned: Plotly is already in).
