# Leaf-off flight checklist (December)

Goal: a ground model (DTM) that really sees the ground under the trees, so tree heights stop being too
short. This is the main design iteration of the project (Phase 6, step 6). The October DTM follows low
vegetation under crowns (Block 2: roughness 0.22 m under crowns vs 0.17 m in the open; 2.5% of forest cells
have "ground" above the surface).

**UNKNOWN** = not recorded anywhere in the repo. Find it in your drone app / WebODM task and write it down;
don't guess. The October survey.json files have altitude and overlap EMPTY.

## Before the flight
- [ ] Leaves are off (most deciduous trees bare). Write "leaf-off" in the flight notes.
- [ ] Wind within the drone's limits. **Never fly in or near storm conditions.**
- [ ] Same flight plan as October forest-large (2026-10-20): area, altitude **UNKNOWN**, front/side overlap
      **UNKNOWN**, camera angle **UNKNOWN**, drone model **UNKNOWN**, planning app **UNKNOWN**.
      Save the plan file in the new survey folder this time.
- [ ] Similar time of day as October (October flight time **UNKNOWN**; the WebODM files are stamped
      2026-10-20 18:22 UTC, which is when processing finished, not the flight).
- [ ] Optional, if the plan allows it: fly lower or with more overlap ONLY as a separate second flight, so the
      repeat flight stays comparable to October (README: lower + more overlap helps under trees).

## WebODM processing
- [ ] Task options include **dsm**, **dtm** and **pc-classify** (README, "Phase 1"). Higher **pc-quality** helps
      under trees (README). The October task's other options: **UNKNOWN** (WebODM: task → "Options" → copy them
      into survey.json notes), so use the same ones if you can find them.
- [ ] Download Assets: orthophoto, DSM, DTM GeoTIFFs.

## Into TIMBER
- [ ] New folder `data/forest-large_2026-12-DD` (the date at the end is read automatically).
- [ ] Sidebar → Flight notes: date, time, **Leaves = leaf-off**, altitude, overlap. Save.
      (Leaf-off turns the health factor and "possibly dead" off: bare trees look dead in the photo.)
- [ ] Choose **forest-large** (October) in the sidebar, then "Ground model (DTM) source" →
      `survey: forest-large_2026-12-DD`. TIMBER lines it up on open ground and shows the offset and the leftover
      noise; expect a GPS offset of about a meter.
- [ ] Ground check page → DTM comparison: open ground vs under canopy, and the CHM each DTM gives.
- [ ] After the field check: the height RMSE for each DTM source (height_rmse_m criterion) is the before/after
      result for the board.
- [ ] Do NOT re-freeze or re-run the standing storm predictions with the new ground model:
      results/storms/standing_before_2026_10_20/ stays as frozen. If you want a leaf-off forecast too,
      freeze a NEW storm entry.

## Checked by the tests
`tests/test_validation.py::test_leaf_off_survey_folder_fixes_tree_heights_end_to_end` builds two survey folders
like these (leaf-on DTM rides up into the crowns, leaf-off DTM 1.5 m off) and checks that TIMBER reads the date and
season, removes the offset, and recovers the true 15 m tree height.
