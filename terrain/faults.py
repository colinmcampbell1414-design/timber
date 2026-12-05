"""Faults in a survey: spikes, holes, missing coverage, file problems and suspicious results.

Nothing here changes the data or a score. Each check FINDS a problem, says how
big it is and where, so the student can decide what to do (fly again, process
again, or explain it). Trees standing on a fault get a "survey fault" note in the
tree table.

The audit's real-data smoke test (scripts/run_real_data.py) uses the same checks.
"""

import numpy as np
import pandas as pd
from scipy import ndimage

# Starting values (all "chosen" sanity limits; a value past one means "look here", not "wrong").
TALLEST_PLAUSIBLE_M = 50.0  # tallest Maryland trees are tulip poplars around 45-50 m (NEEDS SOURCE for the exact figure)
SPIKE_JUMP_M = 10.0  # chosen: a surface point this much higher than its narrow neighborhood is a spike
SPIKE_WIDTH_M = 0.75  # chosen: anything narrower than this sticking up is a spike (real treetops are wider)
GROUND_ABOVE_M = 0.5  # the ground model more than this ABOVE the surface model is impossible
# Plausible density of trees taller than 5 m in a closed eastern deciduous forest. NEEDS SOURCE:
# chosen as a wide sanity band only (a value outside it means "look at the detection", not "wrong").
TREES_PER_HA_RANGE = (50, 1000)
ONE_CLASS_LIMIT = 0.90  # flag if one hazard class holds more than 90% of trees (chosen)
ONE_DIRECTION_LIMIT = 0.30  # flag if more than 30% of trees share one 10-degree direction bin (chosen)
NEAR_FLAT_CURVATURE = 0.005  # 1/m: |curvature| below this counts as "near-flat" ground (chosen)
FLAG_RADIUS_M = 1.0  # a tree is flagged if a fault is within this distance of its top (chosen)

# Every grid fault: what it means and the usual cause (shown on the page).
GRID_FAULTS = {
    "too tall": ("Surface more than {tall:g} m above the ground: taller than any tree here.",
                 "A spike in the surface model or a hole in the ground model."),
    "surface spike": ("A narrow point of the surface model sticks up more than {jump:g} m above its surroundings.",
                      "Bad photo matches (blurry or missing photos, e.g. a lost connection mid-flight)."),
    "ground above surface": ("The ground model is more than {above:g} m ABOVE the surface model, which is impossible.",
                             "The ground model was guessed under the leaves and came out too high."),
    "ground pit (repaired)": ("The ground model dropped far below its surroundings and was repaired.",
                              "The ground wasn't visible under thick canopy."),
    "gap in ground model": ("No ground data inside the mapped area.", "Missing photos or a processing failure."),
    "gap in surface model": ("Ground data but no surface data here.", "The surface model covers less area."),
    "no photo": ("Elevation data but no photo colors here (no health check).", "The photo covers less area."),
}
# The faults that make a tree's height or score doubtful (the photo gap only removes the health check).
TREE_FAULTS = ["too tall", "surface spike", "ground above surface", "ground pit (repaired)", "gap in ground model",
               "gap in surface model"]


def spike_mask(dsm: np.ndarray, cell: float, jump_m: float = SPIKE_JUMP_M, width_m: float = SPIKE_WIDTH_M) -> np.ndarray:
    """Narrow points of the surface model that stick up much higher than their surroundings.

    A "grey opening" shaves off everything narrower than the window (width_m):
    it is the surface as if every narrow bump were cut down. A real treetop is
    wider than the window, so it is barely cut; a one-cell spike is cut down to
    its neighbors. Spike = surface minus the shaved surface is more than jump_m.
    """
    size = int(np.clip(round(width_m / cell), 3, 15)) | 1  # odd number of cells, 3 to 15
    ok = np.isfinite(dsm)
    filled = np.where(ok, dsm, np.nanmin(dsm) if ok.any() else 0.0)
    shaved = ndimage.grey_opening(filled, size=(size, size))
    with np.errstate(invalid="ignore"):
        return ok & (dsm - shaved > jump_m)


def coverage_gaps(valid: np.ndarray) -> np.ndarray:
    """No-data cells INSIDE the mapped area (holes), not the empty space around the map's edge.

    binary_fill_holes fills every empty area that doesn't touch the edge of the
    grid; the holes are what it filled.
    """
    return ndimage.binary_fill_holes(valid) & ~valid


def grid_faults(dtm: np.ndarray, dsm: np.ndarray | None, ortho: np.ndarray | None, cell: float,
                pits: np.ndarray | None = None, tall_m: float = TALLEST_PLAUSIBLE_M, jump_m: float = SPIKE_JUMP_M,
                above_m: float = GROUND_ABOVE_M) -> dict:
    """One True/False grid per fault (same grid as the DTM). Faults that can't be checked are left out."""
    ground_ok = np.isfinite(dtm)
    out = {"gap in ground model": coverage_gaps(ground_ok)}
    if pits is not None:
        out["ground pit (repaired)"] = pits.astype(bool) & ground_ok
    if dsm is not None:
        surface_ok = np.isfinite(dsm)
        chm = dsm - dtm  # canopy height = surface minus ground
        with np.errstate(invalid="ignore"):
            out["too tall"] = chm > tall_m
            out["ground above surface"] = chm < -above_m
        out["surface spike"] = spike_mask(dsm, cell, jump_m)
        out["gap in surface model"] = ground_ok & ~surface_ok & ndimage.binary_fill_holes(surface_ok)
    if ortho is not None:
        photo_ok = np.isfinite(ortho).all(axis=2)
        out["no photo"] = ground_ok & ~photo_ok & ndimage.binary_fill_holes(photo_ok)
    return out


def fault_table(masks: dict, dtm: np.ndarray, dsm: np.ndarray | None, cell: float, settings: dict = None) -> pd.DataFrame:
    """One row per fault: how many cells, how much area, share of the mapped area, the worst value, meaning, cause."""
    s = {"tall": TALLEST_PLAUSIBLE_M, "jump": SPIKE_JUMP_M, "above": GROUND_ABOVE_M, **(settings or {})}
    mapped = max(int(np.isfinite(dtm).sum()), 1)
    chm = dsm - dtm if dsm is not None else None
    rows = []
    for name, mask in masks.items():
        n = int(mask.sum())
        worst = ""
        if n and chm is not None and name in ("too tall", "surface spike"):
            worst = f"highest {np.nanmax(chm[mask]):.1f} m above ground"
        elif n and chm is not None and name == "ground above surface":
            worst = f"up to {-np.nanmin(chm[mask]):.1f} m above the surface"
        # Separate patches (touching cells count as one patch).
        patches = int(ndimage.label(mask)[1]) if n else 0
        meaning, cause = GRID_FAULTS[name]
        rows.append({"fault": name, "cells": n, "patches": patches, "area (m²)": n * cell * cell,
                     "% of mapped area": 100 * n / mapped, "worst": worst,
                     "what it means": meaning.format(**s), "usual cause": cause})
    return pd.DataFrame(rows)


def tree_flags(trees: pd.DataFrame, masks: dict, cell: float, radius_m: float = FLAG_RADIUS_M) -> pd.Series:
    """For each tree, the faults within radius_m of its top ("" when none).

    Uses the tree's row/col on the grid; each fault grid is widened by the
    radius first (binary dilation) and then read at the tree tops.
    """
    flags = [[] for _ in range(len(trees))]
    if len(trees) == 0:
        return pd.Series([], dtype=object)
    r, c = trees["row"].to_numpy().astype(int), trees["col"].to_numpy().astype(int)
    steps = max(1, int(round(radius_m / cell)))
    for name in TREE_FAULTS:
        mask = masks.get(name)
        if mask is None or not mask.any():
            continue
        near = ndimage.binary_dilation(mask, iterations=steps)
        for i in np.flatnonzero(near[r, c]):
            flags[i].append(name)
    return pd.Series([", ".join(f) for f in flags], index=trees.index)


def layer_faults(layers) -> dict:
    """The fault grids for an analysis's Layers, worked out once per survey and kept on disk (packed)."""
    def compute():
        """Find the faults (only when they aren't saved yet)."""
        return pack(grid_faults(layers.dtm.data, layers.dsm.data if layers.dsm is not None else None,
                                layers.ortho, layers.cell[0], layers.pits))
    settings = (TALLEST_PLAUSIBLE_M, SPIKE_JUMP_M, SPIKE_WIDTH_M, GROUND_ABOVE_M, layers.pits is not None)
    return unpack(layers.remember("faults", settings, compute))


def pack(masks: dict) -> dict:
    """Store fault grids 8 cells per byte (for the disk cache)."""
    return {k: (np.packbits(v.ravel()), v.shape) for k, v in masks.items()}


def unpack(packed: dict) -> dict:
    """The reverse of pack: back to one True/False grid per fault."""
    return {k: np.unpackbits(bits, count=int(np.prod(shape))).astype(bool).reshape(shape)
            for k, (bits, shape) in packed.items()}


# ---------------------------------------------------------------------------
# File and setup checks (read the GeoTIFF headers only: fast)
# ---------------------------------------------------------------------------
def file_checks(files: dict, info: dict, cell_size: float, max_cells: float) -> list:
    """Problems with the survey's files and notes. Each item: {"level": "error"/"warning"/"info", "check", "message"}."""
    import rasterio

    out = []

    def add(level, check, message):
        """Note one problem."""
        out.append({"level": level, "check": check, "message": message})

    if files.get("dsm") is None:
        add("error", "DSM missing", "No surface model (...-dsm.tif): trees can't be found.")
    if files.get("ortho") is None:
        add("warning", "Photo missing", "No orthophoto (...-orthophoto.tif): no tree health check.")
    heads = {}
    for kind in ("dtm", "dsm", "ortho"):
        path = files.get(kind)
        if path is None:
            continue
        try:
            with rasterio.open(path) as src:
                heads[kind] = {"crs": src.crs, "res": src.res, "shape": (src.height, src.width),
                               "transform": src.transform, "nodata": src.nodata, "count": src.count,
                               "masked": any(rasterio.enums.MaskFlags.per_dataset in flags for flags in src.mask_flag_enums)}
        except Exception as err:
            add("error", f"{kind.upper()} unreadable", f"{path.name} could not be read: {err}")
    for kind, h in heads.items():
        crs = h["crs"]
        if crs is None:
            add("error", f"{kind.upper()} has no map system", "No coordinate system in the file: positions are unknown.")
        elif crs.is_geographic:
            add("error", f"{kind.upper()} in degrees", "Map units are latitude/longitude degrees, not meters.")
        elif (crs.linear_units or "").lower() not in ("metre", "meter", "m"):
            add("error", f"{kind.upper()} not in meters", f"Map units are '{crs.linear_units}', not meters.")
        t = h["transform"]
        if t.b != 0 or t.d != 0:
            add("warning", f"{kind.upper()} rotated", "The grid is rotated; TIMBER expects north-up grids.")
        if kind in ("dtm", "dsm") and h["nodata"] is None and not h["masked"]:
            add("warning", f"{kind.upper()} has no no-data value",
                "Empty cells may be read as real heights (e.g. 0). WebODM uses -9999.")
    crss = {k: h["crs"] for k, h in heads.items() if h["crs"] is not None}
    if len({c.to_string() for c in crss.values()}) > 1:
        add("error", "Different map systems", "The files use different coordinate systems: "
            + ", ".join(f"{k.upper()} {c.to_string()}" for k, c in crss.items()))
    if "dtm" in heads and "dsm" in heads and (heads["dtm"]["transform"] != heads["dsm"]["transform"]
                                              or heads["dtm"]["shape"] != heads["dsm"]["shape"]):
        add("info", "DSM and DTM grids differ", "Normal for WebODM; TIMBER puts the DSM on the DTM's grid.")
    if "dtm" in heads:
        res = heads["dtm"]["res"][0]
        rows, cols = heads["dtm"]["shape"]
        add("info", "Native cell size", f"The DTM's own cells are {res * 100:.1f} cm ({cols} x {rows} cells).")
        cells_at = rows * cols * (res / cell_size) ** 2 if cell_size else rows * cols
        full = rows * cols
        if full > 4 * max_cells:
            add("warning", "Very big files", f"{full / 1e6:.0f} million cells at full detail: loading reads them all "
                "first, which needs a lot of memory (about 10 GB for 320 million cells).")
        if cells_at > max_cells:
            add("warning", "Big analysis grid", f"About {cells_at / 1e6:.0f} million cells at the chosen cell size.")
    for key, label in (("date", "flight date"), ("time", "flight time"), ("flight_altitude_m", "flight altitude"),
                       ("overlap_percent", "photo overlap")):
        if info.get(key) in (None, ""):
            add("info", f"Missing {label}", f"Fill in the {label} under Flight notes (survey.json) for the records.")
    return out


# ---------------------------------------------------------------------------
# Ground model believability and suspicious results (also used by the audit)
# ---------------------------------------------------------------------------
def dtm_quality(dtm, dsm, crowns, open_mask, cell) -> dict:
    """How believable is the ground model under the trees?

    - below_canopy: share of cells where the "ground" is more than 0.5 m ABOVE the
      surface (CHM = DSM - DTM < -0.5 m). The ground can't be above the treetops,
      so these cells show where the DTM is wrong.
    - near-flat share: curvature = how fast the slope changes (Laplacian:
      d2z/dx2 + d2z/dy2). Real forest floors are bumpy; where the DTM was filled in
      by straight-line interpolation (no ground seen through the leaves) it is
      almost perfectly flat or planar, so curvature is ~0. We compare the share of
      near-flat cells under crowns with the share on open ground.
    """
    chm_raw = dsm - dtm
    ok = np.isfinite(chm_raw)
    below = float((chm_raw[ok] < -GROUND_ABOVE_M).mean()) if ok.any() else float("nan")
    z = np.where(np.isfinite(dtm), dtm, np.nanmedian(dtm))
    lap = (np.roll(z, 1, 0) + np.roll(z, -1, 0) + np.roll(z, 1, 1) + np.roll(z, -1, 1) - 4 * z) / cell ** 2
    flat = np.abs(lap) < NEAR_FLAT_CURVATURE
    inside = (crowns > 0) & np.isfinite(dtm)
    opened = open_mask & np.isfinite(dtm) if open_mask is not None else np.zeros_like(inside)
    # Ground roughness: DTM minus a 5 m smoothed copy. Interpolated ground is smoother than real ground.
    k = max(3, int(round(5.0 / cell)) | 1)
    rough = np.abs(z - ndimage.uniform_filter(z, k))
    return {
        "chm_below_minus_0.5m_frac": below,
        "near_flat_frac_under_crowns": float(flat[inside].mean()) if inside.any() else None,
        "near_flat_frac_open_ground": float(flat[opened].mean()) if opened.any() else None,
        "ground_roughness_m_under_crowns": float(np.median(rough[inside])) if inside.any() else None,
        "ground_roughness_m_open_ground": float(np.median(rough[opened])) if opened.any() else None,
        "near_flat_threshold_per_m": NEAR_FLAT_CURVATURE,
    }


def resultant(deg) -> float:
    """How much a set of directions points one way: 1 = all the same, 0 = spread evenly (mean of unit arrows)."""
    a = np.radians(np.asarray(deg, dtype=float))
    a = a[np.isfinite(a)]
    return float(np.hypot(np.sin(a).mean(), np.cos(a).mean())) if len(a) else float("nan")


def result_warnings(trees: pd.DataFrame, area_ha: float, ground_above_share: float = None) -> list:
    """Suspicious analysis results, in plain sentences (empty list = nothing suspicious)."""
    out = []
    if len(trees) == 0:
        return ["No trees were found."]
    h = trees["height"].to_numpy()
    per_ha = len(trees) / area_ha if area_ha else float("nan")
    classes = trees["class"].value_counts().reindex(["low", "moderate", "high"], fill_value=0)
    r_fall = resultant(trees["fall_dir"])
    r_down = resultant(trees["downhill_dir"]) if "downhill_dir" in trees else float("nan")
    modal_share = float(trees["fall_dir"].value_counts(normalize=True).iloc[0])
    if (h > TALLEST_PLAUSIBLE_M).any():
        out.append(f"{int((h > TALLEST_PLAUSIBLE_M).sum())} trees taller than {TALLEST_PLAUSIBLE_M:.0f} m "
                   f"(tallest {h.max():.1f} m): almost surely DSM spikes or DTM holes, not real trees.")
    if not TREES_PER_HA_RANGE[0] <= per_ha <= TREES_PER_HA_RANGE[1]:
        out.append(f"{per_ha:.0f} trees per hectare is outside the sanity band {TREES_PER_HA_RANGE} (NEEDS SOURCE).")
    if classes.max() / len(trees) > ONE_CLASS_LIMIT:
        out.append(f"{classes.idxmax()} class holds {100 * classes.max() / len(trees):.0f}% of trees: classes barely separate trees.")
    if modal_share > ONE_DIRECTION_LIMIT:
        out.append(f"{100 * modal_share:.0f}% of trees get the same most likely fall direction "
                   f"({trees['fall_dir'].mode().iloc[0]:.0f} deg) while downhill directions vary (resultant {r_down:.2f}): "
                   "on gentle ground the wind term decides the arrow.")
    if r_fall > 0.9 and not (r_down > 0.8):
        out.append(f"Fall directions nearly all point one way (resultant {r_fall:.2f}) although downhill directions "
                   f"vary (resultant {r_down:.2f}): wind term probably dominates.")
    if ground_above_share is not None and ground_above_share > 0.01:
        out.append(f"Ground model above the surface on {100 * ground_above_share:.1f}% of cells.")
    return out
