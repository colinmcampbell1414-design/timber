"""Ground check -> Errors: faults in the survey (spikes, holes, gaps, file problems, suspicious results).

Nothing is changed or removed: this view only shows where the survey is faulty,
so you can decide to fly again, process again, or explain it. Trees within 1 m
of a fault get a "survey fault" note in the Tree hazard table and detail card.
The checks are in terrain/faults.py.
"""

import numpy as np
import pandas as pd
import streamlit as st
from scipy import ndimage

from terrain import faults
from terrain import survey as survey_mod
from terrain.apps import trees as trees_app
from terrain.apps.base import Overlay
from timber_ui import maps
from timber_ui.analysis_page import latest_or_starting_result
from timber_ui.survey_panel import MAX_SAFE_CELLS

# Map colors, most serious first (where faults overlap, the first one is shown).
FAULT_COLORS = {"surface spike": "#ff00ff", "too tall": "#e31a1c", "ground above surface": "#ff7f00",
                "ground pit (repaired)": "#ffd92f", "gap in ground model": "#1f78b4",
                "gap in surface model": "#a6cee3", "no photo": "#bdbdbd"}
MAX_MARKERS = 3000  # small faults are also drawn as dots (a single bad cell would vanish when the map is shrunk)


@st.cache_resource(show_spinner=False, max_entries=2)
def _faults(survey_key: str, tall: float, jump: float, above: float, _survey):
    s = _survey
    masks = faults.grid_faults(s.dtm.data, s.dsm.data if s.dsm is not None else None, s.ortho, s.dtm.pixel_size[0],
                               getattr(s, "pits", None), tall, jump, above)
    table = faults.fault_table(masks, s.dtm.data, s.dsm.data if s.dsm is not None else None, s.dtm.pixel_size[0],
                               {"tall": tall, "jump": jump, "above": above})
    return masks, table


def _class_grid(masks: dict, shape) -> tuple:
    """One grid with a number per fault (NaN = no fault), and the legend classes."""
    grid = np.full(shape, np.nan)
    classes = []
    for value, name in reversed(list(enumerate(FAULT_COLORS))):  # most serious drawn last, so it wins
        if name in masks and masks[name].any():
            grid[masks[name]] = value
            classes.append((value, name, FAULT_COLORS[name]))
    return grid, sorted(classes)


def _fault_dots(masks: dict, transform, cell: float) -> list:
    """The middle of every separate fault patch as a dot (so tiny ones stay visible), most serious first.
    Photo gaps are left as colored cells only: they don't affect heights."""
    xs, ys, colors, hover = [], [], [], []
    for name, color in FAULT_COLORS.items():
        mask = masks.get(name)
        if name not in faults.TREE_FAULTS or mask is None or not mask.any() or len(xs) >= MAX_MARKERS:
            continue
        labels, n = ndimage.label(mask)
        sizes = ndimage.sum(mask, labels, range(1, n + 1))
        centers = ndimage.center_of_mass(mask, labels, range(1, n + 1))
        for (r, c), size in list(zip(centers, sizes))[:MAX_MARKERS - len(xs)]:
            xs.append(transform.c + (c + 0.5) * transform.a)
            ys.append(transform.f + (r + 0.5) * transform.e)
            colors.append(color)
            hover.append(f"{name}: {size * cell * cell:.2f} m²")
    return [{"type": "scatter", "x": xs, "y": ys, "colors": colors, "hover": hover, "size": 7,
             "name": "fault patches"}] if xs else []


def errors_tab(survey):
    st.write("Faults in this survey's files: spikes, holes, gaps in coverage, file setup problems and suspicious "
             "results. **Nothing is changed or removed**; trees near a fault get a *survey fault* note in the "
             "Tree hazard table.")
    s = survey
    info = survey_mod.read_info(s.folder) if getattr(s, "folder", None) else {}
    cell = s.dtm.pixel_size[0]

    with st.form("errors_settings"):
        st.caption("All numbers are **starting values — adjustable**. The tree table's notes always use the starting values.")
        c1, c2, c3 = st.columns(3)
        tall = c1.slider("Too tall: surface above ground more than (m)", 20.0, 100.0, faults.TALLEST_PLAUSIBLE_M, 5.0)
        jump = c2.slider("Spike: sticks up more than (m)", 2.0, 30.0, faults.SPIKE_JUMP_M, 1.0,
                         help=f"Narrower than {faults.SPIKE_WIDTH_M:g} m and this much higher than its surroundings.")
        above = c3.slider("Ground above surface by more than (m)", 0.1, 3.0, faults.GROUND_ABOVE_M, 0.1)
        st.form_submit_button("Check again", type="primary")

    with st.spinner("Looking for faults..."):
        masks, table = _faults(s.key, tall, jump, above, s)
    checks = faults.file_checks(s.files, info, s.settings.get("cell_size") if hasattr(s, "settings") else cell,
                                MAX_SAFE_CELLS)
    result = latest_or_starting_result(trees_app, s, run_if_missing=False)
    trees = result.raw["trees"] if result is not None and "trees" in result.raw else None

    # ---- Summary ------------------------------------------------------------------
    any_fault = np.zeros(s.dtm.shape, dtype=bool)
    for name, m in masks.items():
        if name != "no photo":
            any_fault |= m
    mapped = max(int(np.isfinite(s.dtm.data).sum()), 1)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("File errors", sum(c["level"] == "error" for c in checks))
    c2.metric("File warnings", sum(c["level"] == "warning" for c in checks))
    c3.metric("Mapped area with a fault", f"{100 * any_fault.sum() / mapped:.2f}%")
    if trees is not None:
        flagged = trees["survey fault"].astype(str).str.len() > 0 if "survey fault" in trees else pd.Series(False)
        c4.metric("Trees near a fault", f"{int(flagged.sum())} of {len(trees)}")
    else:
        c4.metric("Trees near a fault", "–", help="Open Tree hazard first to find the trees.")

    part = st.segmented_control("Show", ["Spikes, holes and gaps", "Files and setup", "Suspicious results"],
                                default="Spikes, holes and gaps", key="errors_part") or "Spikes, holes and gaps"

    if part == "Spikes, holes and gaps":
        st.dataframe(table, hide_index=True, width="stretch", column_config={
            "area (m²)": st.column_config.NumberColumn(format="%.1f"),
            "% of mapped area": st.column_config.NumberColumn(format="%.3f")})
        grid, classes = _class_grid(masks, s.dtm.shape)
        if classes:
            overlay = Overlay("Survey faults", grid, classes=classes)
            fig = maps.interactive_map(s, overlay, _fault_dots(masks, s.dtm.transform, cell),
                                       use_photo=s.ortho is not None, opacity=0.9, view_key="errors_map")
            maps.show_interactive(fig, "errors_map")
            st.caption("Colored cells: faults. Dots: the middle of each patch of a fault that affects tree heights (point at one for its size), so "
                       "even a single bad cell can be found. Zoom with the mouse.")
        else:
            st.success("No spikes, holes or gaps found with these settings.")
        if trees is not None and "survey fault" in trees:
            near = trees[trees["survey fault"].astype(str).str.len() > 0]
            if len(near):
                st.markdown(f"**Trees near a fault ({len(near)})**: their height and score may be wrong.")
                st.dataframe(near[["tree", "class", "height", "survey fault"]].rename(
                    columns={"height": "height (m)"}).round(1), hide_index=True, width="stretch")

    elif part == "Files and setup":
        if not checks:
            st.success("No file problems found.")
        for c in checks:
            show = {"error": st.error, "warning": st.warning, "info": st.info}[c["level"]]
            show(f"**{c['check']}**: {c['message']}")

    else:
        if trees is None:
            st.info("Open **Tree hazard** first: these checks look at its results.")
        else:
            area_ha = mapped * cell * cell / 1e4
            ground_above = float(masks["ground above surface"].sum() / mapped) if "ground above surface" in masks else None
            notes = faults.result_warnings(trees, area_ha, ground_above)
            if notes:
                for n in notes:
                    st.warning(n, icon="⚠️")
            else:
                st.success("Nothing suspicious in the tree results.")
            st.caption("These are sanity limits (chosen; see terrain/faults.py). Past one means 'look here', not "
                       "'wrong'. The audit's real-data check uses the same ones.")
