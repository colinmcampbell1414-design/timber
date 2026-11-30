"""Make the printable BLIND field packet from the frozen predictions.

    python scripts/make_field_packet.py

Reads results/storms/standing_before_2026_10_20/ through storm.load_frozen (so the
trees are exactly the frozen ones, and an edited file is refused) and writes
results/field_packet_<today>/:
  README.md            one page: what to bring, how to fill each column, the blind rule
  field_sheet.csv      TAKE ALONG: code, position, trail distance/bearing, blank columns
  field_booklet.html   PRINT: one photo card per code (2 per page), same order as the sheet
  plot_sheet.csv       TAKE ALONG: 4 detection check plots (12 m radius), blank count column
  plot_booklet.html    PRINT: one photo card per plot
  KEEP_HOME/field_key.csv   which code is which tree, its group and score. Do not take it to the woods.
  KEEP_HOME/leak_check.json the automatic check that the take-along files give nothing away
Same choices as the app's Field check page: 30 high + 30 low trees taller than 10 m,
within 30 m of a trail or road, seed 42.
"""

import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

FROZEN = ROOT / "results" / "storms" / "standing_before_2026_10_20"
N_PER_GROUP, MIN_HEIGHT_M, TRAIL_M, SEED = 30, 10.0, 30.0, 42  # the app's starting values (Field check page)
N_PLOTS, PLOT_RADIUS_M = 4, 12.0  # 3-5 plots asked for; 12 m is the app's starting radius
# Words that must never appear in a take-along file's column names (they would give the group away).
FORBIDDEN = ["hazard", "score", "group", "rank", "height", "reason", "tree", "class", "priority", "baseline", "f_"]


def choose_plots(trees: pd.DataFrame, dtm_path, n=N_PLOTS, radius=PLOT_RADIUS_M, seed=SEED) -> pd.DataFrame:
    """Plot centers spread across the forest: start at a random reachable tall tree, then repeatedly take the
    candidate farthest from the plots chosen so far (farthest-point sampling). A center only counts if the whole
    circle has ground-model data (not cut off by the map edge). Chosen without looking at hazard scores."""
    import rasterio

    rng = np.random.default_rng(seed)
    cand = trees[(trees["height"] > MIN_HEIGHT_M) & (trees["trail_dist_m"] <= TRAIL_M)][["x", "y"]].to_numpy()
    ang = np.linspace(0, 2 * np.pi, 16, endpoint=False)
    with rasterio.open(dtm_path) as src:
        def whole_circle(x, y):
            pts = [(x + radius * np.cos(a), y + radius * np.sin(a)) for a in ang] + [(x, y)]
            vals = np.array([v[0] for v in src.sample(pts)], dtype=float)
            return bool(np.all(np.isfinite(vals) & (vals != src.nodata)))
        ok = np.array([whole_circle(x, y) for x, y in cand])
    cand = cand[ok]
    chosen = [cand[rng.integers(len(cand))]]
    while len(chosen) < n:
        d = np.min([np.hypot(*(cand - c).T) for c in chosen], axis=0)  # distance to the nearest chosen plot
        chosen.append(cand[np.argmax(d)])
    xy = np.array(chosen)
    return pd.DataFrame({"plot_id": np.arange(1, n + 1), "x": xy[:, 0], "y": xy[:, 1], "radius_m": radius})


def leak_check(sheet: pd.DataFrame, plots_sheet: pd.DataFrame, key: pd.DataFrame) -> dict:
    """Automatic check that the take-along sheets give nothing away."""
    from terrain.validation import SHEET_COLUMNS

    bad_cols = [c for df in (sheet, plots_sheet) for c in df.columns
                if any(w in c.lower() for w in FORBIDDEN) and c != "observed_height_m"]
    groups = key.set_index("code").loc[sheet["code"], "group"].to_numpy()
    first_half_high = float(np.mean(groups[: len(groups) // 2] == "high"))
    return {
        "sheet_columns_exactly_the_blind_set": list(sheet.columns) == SHEET_COLUMNS,
        "forbidden_column_names": bad_cols,
        "blank_columns_empty": bool((sheet[[c for c in SHEET_COLUMNS[5:]]].astype(str) == "").all().all()),
        "tree_ids_on_sheet": bool(sheet["code"].isin(key["tree"]).any() and "tree" in sheet.columns),
        "share_of_high_trees_in_first_half_of_sheet": round(first_half_high, 2),  # about 0.5 if well shuffled
        "codes_sorted_by_score": bool(pd.Series(key.set_index("code").loc[sheet["code"], "hazard"].to_numpy())
                                      .is_monotonic_decreasing),
        "passed": None,
    }


def main():
    from terrain import storm, survey, validation
    from timber_ui import booklets

    trees, _, info = storm.load_frozen(FROZEN)  # refuses an edited file
    folder = ROOT / "data" / info["settings"]["survey"]["name"]
    files = survey.find_files(folder)
    grids = storm.load_frozen_grids(FROZEN)
    with __import__("rasterio").open(files["dtm"]) as src:
        crs = src.crs
    cell = info["settings"]["survey"]["cell_size"]
    # The crown grid's transform: the frozen trees and grid share the survey grid (same settings as the freeze).
    s = survey.prepare(folder, cell, info["settings"]["survey"]["pit_depth"], info["settings"]["survey"]["detrend"],
                       cache_dir=None)
    assert list(s.dtm.shape) == info["settings"]["survey"]["shape"], "survey grid differs from the frozen one"
    transform, crowns = s.dtm.transform, grids["crowns"]

    out = ROOT / "results" / f"field_packet_{date.today().isoformat()}"
    home = out / "KEEP_HOME"
    home.mkdir(parents=True, exist_ok=True)

    sheet, key = validation.blind_field_sample(trees, N_PER_GROUP, MIN_HEIGHT_M, TRAIL_M, SEED)
    plots = choose_plots(trees, files["dtm"])
    lon, lat = __import__("terrain.io", fromlist=["map_to_latlon"]).map_to_latlon(plots["x"].to_numpy(),
                                                                               plots["y"].to_numpy(), crs)
    plots["latitude"], plots["longitude"] = np.round(lat, 7), np.round(lon, 7)
    plots_sheet = validation.plot_sheet(plots)

    check = leak_check(sheet, plots_sheet, key)
    check["passed"] = (check["sheet_columns_exactly_the_blind_set"] and not check["forbidden_column_names"]
                       and check["blank_columns_empty"] and not check["tree_ids_on_sheet"]
                       and not check["codes_sorted_by_score"])
    if not check["passed"]:
        raise SystemExit(f"Leak check FAILED, nothing written: {check}")

    def view(x, y, size_m):  # sharp 10 cm photo for each card
        return booklets.sharp_view(files["ortho"], crs, crowns, transform, x, y, size_m)

    sheet.to_csv(out / "field_sheet.csv", index=False)
    plots_sheet.to_csv(out / "plot_sheet.csv", index=False)
    key.to_csv(home / "field_key.csv", index=False)
    (home / "leak_check.json").write_text(json.dumps({"source": "real", **check}, indent=2), encoding="utf-8")
    (out / "field_booklet.html").write_text(booklets.tree_booklet_html(key, sheet, None, transform, crowns, view),
                                            encoding="utf-8")
    (out / "plot_booklet.html").write_text(booklets.plot_booklet_html(plots, None, transform, view), encoding="utf-8")
    print(f"Wrote {out}: {len(sheet)} trees ({(key['group'] == 'high').sum()} high), {len(plots)} plots")
    print("leak check:", check)
    print("high group hazard range:", key[key.group == "high"].hazard.min(), "-", key[key.group == "high"].hazard.max(),
          "| low:", key[key.group == "low"].hazard.min(), "-", key[key.group == "low"].hazard.max())


if __name__ == "__main__":
    main()
