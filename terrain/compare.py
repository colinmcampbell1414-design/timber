"""Compare two surveys of the same forest (accuracy check).

Use: a close-to-ground survey (DJI Avata 360) against the high drone survey, or
any two surveys of the same place. Survey A is the REFERENCE (the one chosen in
the sidebar); survey B is the one being checked. Nothing here changes a risk
score: it only measures how much the two surveys agree.

What is compared, only where BOTH surveys have data:
1. Position: how far B is shifted sideways from A (a georeferencing error).
2. Ground model: B's DTM minus A's DTM after lining them up in height
   (absolute height is not trusted, so the offset and tilt are removed first).
3. Trees: which trees are found in both surveys, only in A, or only in B,
   how far apart the matched tree tops are, and their height difference.
4. Risk: do the two surveys rank the same trees as most dangerous?
"""

import numpy as np
import pandas as pd
from scipy import stats
from scipy.spatial import cKDTree

from terrain import accuracy, fusion, storm

# Starting values (adjustable in the screen).
MATCH_RADIUS_M = 2.0  # two tree tops closer than this (after removing the shift) are the same tree
TOP_N = 20  # size of the "most dangerous" list compared between the surveys


def cells_of(x, y, transform, shape):
    """Row and column of map points on a grid (-1 when outside the grid)."""
    c = np.floor((np.asarray(x, dtype=float) - transform.c) / transform.a).astype(int)
    r = np.floor((np.asarray(y, dtype=float) - transform.f) / transform.e).astype(int)
    inside = (r >= 0) & (r < shape[0]) & (c >= 0) & (c < shape[1])
    return np.where(inside, r, -1), np.where(inside, c, -1)


def in_area(x, y, mask: np.ndarray, transform) -> np.ndarray:
    """True for points that fall on a True cell of `mask`."""
    r, c = cells_of(x, y, transform, mask.shape)
    ok = r >= 0
    out = np.zeros(len(r), dtype=bool)
    out[ok] = mask[r[ok], c[ok]]
    return out


def match_trees(xa, ya, xb, yb, max_dist_m: float = MATCH_RADIUS_M) -> pd.DataFrame:
    """Pair each tree in B with at most one tree in A (and the other way round).

    Closest pairs are taken first ("greedy"), so one tree can't be matched twice.
    Returns one row per pair: index in A, index in B, distance (m).
    """
    xa, ya, xb, yb = (np.asarray(v, dtype=float) for v in (xa, ya, xb, yb))
    if len(xa) == 0 or len(xb) == 0:
        return pd.DataFrame({"a": pd.Series(dtype=int), "b": pd.Series(dtype=int), "dist_m": pd.Series(dtype=float)})
    tree = cKDTree(np.column_stack([xa, ya]))
    # Up to 3 candidates in A for each tree in B, then keep the closest unused pairs.
    dist, idx = tree.query(np.column_stack([xb, yb]), k=min(3, len(xa)), distance_upper_bound=max_dist_m)
    dist, idx = np.atleast_2d(dist.T).T, np.atleast_2d(idx.T).T
    pairs = [(d, a, b) for b in range(len(xb)) for d, a in zip(dist[b], idx[b]) if np.isfinite(d)]
    used_a, used_b, rows = set(), set(), []
    for d, a, b in sorted(pairs):
        if a not in used_a and b not in used_b:
            used_a.add(a)
            used_b.add(b)
            rows.append((int(a), int(b), float(d)))
    return pd.DataFrame(rows, columns=["a", "b", "dist_m"])


def match_with_shift(trees_a: pd.DataFrame, trees_b: pd.DataFrame, east_m: float = 0.0, north_m: float = 0.0,
                     max_dist_m: float = MATCH_RADIUS_M):
    """Match trees after undoing a sideways shift of B, then refine the shift once.

    First guess: the shift measured from the surface models. Refined: the
    median offset of the matched tree tops (a median ignores the few wrong pairs).
    Returns (matches, east_m, north_m) with the shift that was finally removed.
    """
    for _ in range(2):
        m = match_trees(trees_a["x"], trees_a["y"], trees_b["x"] - east_m, trees_b["y"] - north_m, max_dist_m)
        if len(m) < 3:
            break
        # Offset of each pair = where B shows the tree minus where A shows it.
        de = trees_b["x"].to_numpy()[m["b"]] - trees_a["x"].to_numpy()[m["a"]]
        dn = trees_b["y"].to_numpy()[m["b"]] - trees_a["y"].to_numpy()[m["a"]]
        east_m, north_m = float(np.median(de)), float(np.median(dn))
    m = match_trees(trees_a["x"], trees_a["y"], trees_b["x"] - east_m, trees_b["y"] - north_m, max_dist_m)
    return m, east_m, north_m


def ground_agreement(dtm_a: np.ndarray, dtm_b: np.ndarray, dsm_a: np.ndarray, cell: float) -> dict:
    """How well two ground models (already on one grid and lined up in height) agree.

    Difference = B - A on every cell where both have data. Returns the error
    statistics (meters) for all shared ground, plus the open-ground vs
    under-canopy table from fusion.compare_dtms (ground under trees is the hard part).
    """
    diff = dtm_b - dtm_a
    table = fusion.compare_dtms({"A": dtm_a, "B": dtm_b}, "A", dsm_a, cell)
    return {"stats": accuracy.error_stats(diff), "table": table.iloc[[1]].reset_index(drop=True), "diff": diff}


def top_overlap(score_a, score_b, top: int = TOP_N) -> float:
    """Share of the `top` highest-scored trees in A that are also in B's top list (same trees, 0 to 1)."""
    n = min(top, len(score_a))
    if n == 0:
        return np.nan
    best_a = set(np.argsort(-np.asarray(score_a, dtype=float), kind="stable")[:n])
    best_b = set(np.argsort(-np.asarray(score_b, dtype=float), kind="stable")[:n])
    return len(best_a & best_b) / n


def tree_agreement(trees_a: pd.DataFrame, trees_b: pd.DataFrame, shared: np.ndarray, transform,
                   east_m: float = 0.0, north_m: float = 0.0, max_dist_m: float = MATCH_RADIUS_M,
                   top: int = TOP_N) -> dict:
    """Trees found in both surveys, their positions, heights and risk scores.

    shared: grid (on A's grid) of cells where both surveys have data. Trees
    outside it are left out, so a short close-to-ground flight is not blamed
    for missing trees it never flew over. B's trees are tested at their
    shift-corrected position.
    """
    a = trees_a[in_area(trees_a["x"], trees_a["y"], shared, transform)].reset_index(drop=True)
    b_in = in_area(trees_b["x"] - east_m, trees_b["y"] - north_m, shared, transform)
    b = trees_b[b_in].reset_index(drop=True)
    m, east_m, north_m = match_with_shift(a, b, east_m, north_m, max_dist_m)
    pa, pb = a.iloc[m["a"]].reset_index(drop=True), b.iloc[m["b"]].reset_index(drop=True)

    table = pd.DataFrame({
        "tree A": pa["tree"], "tree B": pb["tree"], "x": pa["x"], "y": pa["y"],
        "position difference (m)": m["dist_m"].to_numpy(),
        "height A (m)": pa["height"], "height B (m)": pb["height"],
        "height B - A (m)": pb["height"] - pa["height"],
        "hazard A": pa["hazard"], "hazard B": pb["hazard"], "group A": pa["class"], "group B": pb["class"]})
    heights = accuracy.error_stats(table["height B - A (m)"])
    n = len(table)
    # Spearman rank correlation: 1 = both surveys put the matched trees in exactly the same order of risk.
    rho = float(stats.spearmanr(table["hazard A"], table["hazard B"]).statistic) if n >= 3 else np.nan
    high_a = int((a["class"] == "high").sum())
    return {
        "trees_a": len(a), "trees_b": len(b), "matched": n,
        "only_a": len(a) - n, "only_b": len(b) - n,
        # Share of A's trees that B also found, and of B's trees that A also found.
        "found_in_b_share": n / len(a) if len(a) else np.nan,
        "found_in_a_share": n / len(b) if len(b) else np.nan,
        "shift_east_m": east_m, "shift_north_m": north_m,
        "median_position_difference_m": float(m["dist_m"].median()) if n else np.nan,
        "height": heights,
        "hazard_rank_correlation": rho,
        "top_overlap": top_overlap(table["hazard A"], table["hazard B"], top) if n else np.nan,
        "top_n": int(min(top, n)),
        "same_group_share": float((table["group A"] == table["group B"]).mean()) if n else np.nan,
        "high_in_a": high_a,
        "high_in_a_matched": int((table["group A"] == "high").sum()),
        "table": table,
    }


def compare_surveys(a: dict, b: dict, trees_a: pd.DataFrame, trees_b: pd.DataFrame, transform, cell: float,
                    max_dist_m: float = MATCH_RADIUS_M, top: int = TOP_N) -> dict:
    """The whole comparison.

    a, b: {"dsm": grid, "dtm": grid} with B ALREADY RESAMPLED onto A's grid.
    trees_a, trees_b: each survey's own tree table (columns x, y, height, hazard, class, tree).
    Steps: line B up with A (sideways shift, then height offset and tilt on stable open
    ground; no local warping, which would hide real height differences), compare the
    ground models on shared cells, then the trees.
    """
    shared = np.isfinite(a["dtm"]) & np.isfinite(b["dtm"]) & np.isfinite(a["dsm"]) & np.isfinite(b["dsm"])
    if shared.sum() < 100:
        raise ValueError("The two surveys hardly overlap (fewer than 100 shared cells): nothing to compare.")
    aligned, report = storm.align_surveys({"dsm": a["dsm"], "dtm": a["dtm"]}, {"dsm": b["dsm"], "dtm": b["dtm"]},
                                          cell, warp_window_m=0.0)
    ground = ground_agreement(a["dtm"], aligned["dtm"], a["dsm"], cell)
    trees = tree_agreement(trees_a, trees_b, shared, transform, report["shift_east_m"], report["shift_north_m"],
                           max_dist_m, top)
    return {"alignment": report, "ground": ground, "trees": trees, "shared_share": float(shared.mean()),
            "shared_ha": float(shared.sum() * cell * cell / 10000), "shared": shared}


def sentences(r: dict, name_a: str, name_b: str) -> list:
    """Plain-language summary of a comparison (for the screen and the results file)."""
    t, g, al = r["trees"], r["ground"]["stats"], r["alignment"]
    out = [f"{name_b} was compared with {name_a} on {r['shared_ha']:.2f} ha that both surveys cover.",
           f"Sideways, {name_b} sits {al['shift_m']:.2f} m from {name_a} (georeferencing difference, removed before comparing).",
           f"After lining up the heights, the two ground models differ by {g['rmse']:.2f} m RMS "
           f"(90% of cells within {g['le90']:.2f} m)."]
    if t["trees_a"]:
        out.append(f"{t['matched']} trees were found in both; {t['only_a']} only in {name_a}, {t['only_b']} only in "
                   f"{name_b} ({t['found_in_b_share'] * 100:.0f}% of {name_a}'s trees were found again).")
    if t["matched"]:
        h = t["height"]
        out.append(f"Matched tree heights: {name_b} minus {name_a} = {h['mean']:+.2f} m on average, {h['rmse']:.2f} m RMS.")
    if t["matched"] >= 3:
        out.append(f"Risk ranking agreement (Spearman) {t['hazard_rank_correlation']:.2f}; "
                   f"{t['top_overlap'] * 100:.0f}% of {name_a}'s top {t['top_n']} matched trees are also in "
                   f"{name_b}'s top {t['top_n']}; {t['same_group_share'] * 100:.0f}% are in the same risk group.")
    if t["matched"] < 10:
        out.append(f"Only {t['matched']} matched trees: a small sample, so treat these numbers as a first look.")
    return out


def summary_numbers(r: dict) -> dict:
    """The numbers saved in results/survey_comparison.json (no grids or tables)."""
    t = {k: v for k, v in r["trees"].items() if k != "table"}
    return {"alignment": r["alignment"], "ground": r["ground"]["stats"],
            "ground_by_cover": r["ground"]["table"].to_dict("records"), "trees": t,
            "shared_ha": r["shared_ha"], "shared_share": r["shared_share"]}
