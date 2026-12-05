"""Run the whole tree pipeline on every REAL forest survey in data/ and write a report.

    python scripts/run_real_data.py                 all forest surveys, app's default cell size
    python scripts/run_real_data.py forest 0.25     one survey at a chosen cell size (m)

For each survey it writes results/<survey>/run_report.json (source: real) and
results/<survey>/trees.csv (the full tree table). The report has:
  - time and peak memory of each step (each survey runs in its own process, so
    the memory numbers are for that survey alone);
  - trees found, trees per hectare, heights, hazard score spread, class counts;
  - missing values (NaN) in any factor, score or direction;
  - ground model (DTM) quality under the canopy;
  - warning flags (written as warnings, the data is never "fixed").
Synthetic data is never used here.
"""

import ctypes
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

MEMORY_LIMIT_GB = 8.0  # a normal laptop (sprint decision D0.2)
# The sanity limits and checks live in terrain/faults.py (shared with the Errors view in Ground check).


def peak_memory_gb() -> float:
    """Most memory this process has used so far (peak working set), in GB."""
    if sys.platform == "win32":
        class Counters(ctypes.Structure):
            _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong)] + [
                (n, ctypes.c_size_t) for n in ("PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                                               "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage",
                                               "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]
        c = Counters()
        c.cb = ctypes.sizeof(c)
        k32 = ctypes.windll.kernel32
        k32.GetCurrentProcess.restype = ctypes.c_void_p  # a 64-bit handle, not a 32-bit int
        k32.K32GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong]
        k32.K32GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(c), c.cb)
        return c.PeakWorkingSetSize / 1e9
    import resource
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6  # Linux reports kB


def forest_surveys() -> list:
    """Survey folders in data/ that have both a DTM and a DSM (the yard has no trees to speak of)."""
    from terrain import survey
    out = []
    for folder in sorted((ROOT / "data").iterdir()) if (ROOT / "data").exists() else []:
        if folder.is_dir() and folder.name != "yard":
            files = survey.find_files(folder)
            if files["dtm"] is not None and files["dsm"] is not None:
                out.append(folder)
    return out


def run_one(folder: Path, cell_size: float | None, write: bool = True) -> dict:
    from terrain import faults, survey, treefall, validation
    from terrain.apps import base, trees as trees_app
    from terrain.selfcheck import DefaultWidgets
    from timber_ui.survey_panel import default_cell_cm

    steps, warnings = {}, []
    files = survey.find_files(folder)
    cell_size = cell_size or default_cell_cm(files["dtm"]) / 100
    start = time.time()
    s = survey.prepare(folder, cell_size, 10.0, False, cache_dir=None)  # no cache: a real, full run
    steps["prepare survey (read, resample, pit repair, water flow)"] = (time.time() - start, peak_memory_gb())
    info = survey.read_info(folder)
    width = s.dtm.shape[1] * s.dtm.pixel_size[0]
    layers = base.Layers(dtm=s.dtm, dsm=s.dsm, ortho=s.ortho, flow_result=s.flow)
    p = trees_app.params(DefaultWidgets(), {"width_m": width, "season": info["season"]})

    # Time each step inside treefall.analyze by wrapping the step functions.
    timed = ["open_ground_mask", "detect_features", "detect_trees", "measure_trees", "hazard_factors",
             "fall_probabilities", "exposure_maps", "landing_chances", "detect_logs"]
    originals = {name: getattr(treefall, name) for name in timed}

    def wrap(name):
        def inner(*a, **kw):
            t0 = time.time()
            out = originals[name](*a, **kw)
            steps[name] = (time.time() - t0, peak_memory_gb())
            return out
        return inner

    for name in timed:
        setattr(treefall, name, wrap(name))
    start = time.time()
    try:
        result = trees_app.run(layers, p)
    finally:
        for name, fn in originals.items():
            setattr(treefall, name, fn)
    steps["tree pipeline total (incl. slope, wetness, photo layers)"] = (time.time() - start, peak_memory_gb())
    raw = result.raw
    t = raw["trees"]

    start = time.time()
    F = validation.factor_matrix(t, list(p["weights"]))
    validation.sensitivity_one_at_a_time(F, p["weights"])
    validation.sensitivity_random(F, p["weights"])
    steps["weight sensitivity (500 sets)"] = (time.time() - start, peak_memory_gb())

    area_ha = float(np.isfinite(s.dtm.data).sum() * layers.cell_area / 1e4)
    h = t["height"].to_numpy()
    per_ha = len(t) / area_ha
    classes = t["class"].value_counts().reindex(["low", "moderate", "high"], fill_value=0)
    nan_counts = {c: int(t[c].isna().sum()) for c in [f"f_{n}" for n in treefall.FACTORS] + ["hazard", "fall_dir", "priority"]
                  if c in t}
    open_mask = trees_app.canopy_height(layers) < p["open_height"]  # open ground: canopy lower than 0.5 m
    quality = faults.dtm_quality(s.dtm.data, s.dsm.data, raw["crowns"], open_mask, layers.cell[0])

    # Fall direction check: do the predicted directions follow the ground, or all point one way?
    r_fall = faults.resultant(t["fall_dir"])
    r_down = faults.resultant(t["downhill_dir"]) if "downhill_dir" in t else float("nan")
    modal_share = float(t["fall_dir"].value_counts(normalize=True).iloc[0])

    warnings += faults.result_warnings(t, area_ha, quality["chm_below_minus_0.5m_frac"])
    if any(nan_counts.values()):
        warnings.append(f"Missing values: { {k: v for k, v in nan_counts.items() if v} }")
    peak = max(m for _, m in steps.values())
    if peak > MEMORY_LIMIT_GB:
        warnings.append(f"Peak memory {peak:.1f} GB is above the {MEMORY_LIMIT_GB:.0f} GB laptop limit: a bug to fix.")

    out_dir = ROOT / "results" / folder.name
    default = abs(cell_size - default_cell_cm(files["dtm"]) / 100) < 1e-9
    tag = "" if default else f"_{cell_size * 100:g}cm"  # other cell sizes don't overwrite the default run
    report = {
        "source": "real", "survey": folder.name, "survey_date_from_file": info.get("date") or None,
        "season": info["season"], "cell_size_m": cell_size, "grid": list(s.dtm.shape), "map_width_m": width,
        "area_ha": area_ha, "computer": "Lenovo 83KS, Core Ultra 7 255U, 31 GB RAM",
        "steps": {k: {"seconds": round(v[0], 2), "peak_memory_gb_so_far": round(v[1], 2)} for k, v in steps.items()},
        "total_seconds": round(steps["prepare survey (read, resample, pit repair, water flow)"][0]
                               + steps["tree pipeline total (incl. slope, wetness, photo layers)"][0], 1),
        "peak_memory_gb": round(peak, 2),
        "trees": int(len(t)), "trees_per_ha": per_ha,
        "height_m": {"min": float(h.min()), "median": float(np.median(h)), "max": float(h.max()),
                     "over_10m": int((h > 10).sum())},
        "hazard": {q: float(np.percentile(t["hazard"], q)) for q in (0, 10, 25, 50, 75, 90, 99, 100)},
        "classes": {k: int(v) for k, v in classes.items()},
        "class_mode": p["class_mode"], "weights": p["weights"],
        "nan_counts": nan_counts,
        "fall_direction": {"resultant_length": r_fall, "downhill_resultant_length": r_down,
                           "share_in_most_common_bin": modal_share,
                           "most_common_dir_deg": float(t["fall_dir"].mode().iloc[0])},
        "logs_found": int(len(raw["logs"])),
        "features": {k: int(v.sum()) for k, v in raw["masks"].items()},
        "dtm_quality": quality, "warnings": warnings,
        "flags_used": {"one_direction_limit": faults.ONE_DIRECTION_LIMIT, "tallest_plausible_m": faults.TALLEST_PLAUSIBLE_M,
                       "trees_per_ha_range": faults.TREES_PER_HA_RANGE, "one_class_limit": faults.ONE_CLASS_LIMIT},
    }
    if write:
        out_dir.mkdir(parents=True, exist_ok=True)
        t.to_csv(out_dir / f"trees{tag}.csv", index=False)
        (out_dir / f"run_report{tag}.json").write_text(json.dumps(validation._jsonable(report), indent=2), encoding="utf-8")
    return report


def main():
    check = "--check" in sys.argv  # used by scripts/audit.py: run and report, write nothing
    args = [a for a in sys.argv[1:] if a != "--check"]
    if args and args[0] != "--all":
        folder = ROOT / "data" / args[0]
        cell = float(args[1]) if len(args) > 1 else None
        r = run_one(folder, cell, write=not check)
        print(json.dumps({k: r[k] for k in ("survey", "cell_size_m", "trees", "trees_per_ha", "total_seconds",
                                            "peak_memory_gb", "nan_counts", "warnings")}, indent=1, default=str))
        return 0
    surveys = forest_surveys()
    if not surveys:
        print("No real forest surveys in data/: nothing to run.")
        return 0
    for folder in surveys:  # each in its own process, so memory numbers are per survey
        print(f"=== {folder.name}", flush=True)
        subprocess.run([sys.executable, __file__, folder.name], cwd=ROOT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
