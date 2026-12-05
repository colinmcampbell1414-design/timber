"""Survey comparison page: check one survey against another of the same forest.

The survey chosen in the sidebar is the REFERENCE (A). The one picked here (B),
for example a close-to-ground DJI Avata 360 survey, is checked against it.
Both are prepared with the same settings and their trees are found with the
Tree hazard page's starting values, so the comparison is fair. The math is in
terrain/compare.py; nothing here changes any risk score.
"""

import numpy as np
import plotly.graph_objects as go
import streamlit as st

from terrain import compare, io, validation
from terrain import survey as survey_mod
from terrain.apps import trees as trees_app
from timber_ui import survey_panel
from timber_ui.analysis_page import latest_or_starting_result
from timber_ui.paths import DATA_ROOT, WORK_DIR, survey_folders
from timber_ui.style import DISCLAIMER
from timber_ui.widgets import show_metrics, show_table

RESULTS_FILE = "results/survey_comparison.json"


def load_other(name: str, settings: dict):
    """Survey B, prepared with the same cell size, pit repair and tilt setting as survey A."""
    folder = DATA_ROOT / name
    files = survey_mod.find_files(folder)
    version = survey_mod.fingerprint(files, settings["cell_size"], settings["pit_depth"], settings["detrend"])
    s = survey_panel.load_survey(str(folder), settings["cell_size"], settings["pit_depth"], settings["detrend"], version)
    s.key, s.folder, s.settings = version, folder, settings
    return s


@st.cache_resource(show_spinner=False, max_entries=1)
def run_comparison(key_a: str, key_b: str, radius: float, top: int, _a, _b, _trees_a, _trees_b):
    """Put B onto A's grid and compare (kept in memory for the last pair of surveys)."""
    b_dtm = io.resample_to_grid(_b.dtm, _a.dtm).data
    b_dsm = io.resample_to_grid(_b.dsm, _a.dtm).data
    return compare.compare_surveys({"dtm": _a.dtm.data, "dsm": _a.dsm.data}, {"dtm": b_dtm, "dsm": b_dsm},
                                   _trees_a, _trees_b, _a.dtm.transform, _a.dtm.pixel_size[0], radius, top)


def difference_map(diff: np.ndarray, transform, limit: float):
    """Ground model difference B - A as a colored map (shrunk to at most 800 cells across)."""
    step = max(1, int(np.ceil(max(diff.shape) / 800)))
    d = diff[::step, ::step]
    cell = abs(transform.a) * step
    fig = go.Figure(go.Heatmap(z=d[::-1], x0=0, dx=cell, y0=0, dy=cell, colorscale="RdBu_r", zmid=0,
                               zmin=-limit, zmax=limit, colorbar=dict(title="B - A (m)")))
    fig.update_layout(template="plotly_dark", height=520, margin=dict(l=10, r=10, t=30, b=10),
                      xaxis_title="Meters east of left edge", yaxis_title="Meters north of bottom edge",
                      yaxis_scaleanchor="x")
    return fig


def height_scatter(table, name_a, name_b):
    """Matched tree heights: A across, B up, with the 1:1 line (perfect agreement)."""
    top = float(max(table["height A (m)"].max(), table["height B (m)"].max(), 1)) * 1.05
    fig = go.Figure([
        go.Scatter(x=[0, top], y=[0, top], mode="lines", name="1:1 (same height)", line=dict(dash="dash", color="gray")),
        go.Scatter(x=table["height A (m)"], y=table["height B (m)"], mode="markers", name="matched tree",
                   text=[f"Tree {int(a)} / {int(b)}" for a, b in zip(table["tree A"], table["tree B"])])])
    fig.update_layout(template="plotly_dark", height=450, margin=dict(l=10, r=10, t=30, b=10),
                      xaxis_title=f"Height in {name_a} (m)", yaxis_title=f"Height in {name_b} (m)")
    return fig


def compare_page(survey):
    st.warning(f"**{DISCLAIMER}**")
    st.title("Survey comparison")
    st.caption("Accuracy check: how well another survey of the same forest (for example a close-to-ground "
               "DJI Avata 360 flight) agrees with the survey chosen in the sidebar. It never changes a risk score.")
    if survey is None:
        st.info("Choose the reference survey in the sidebar first.")
        return
    others = [p.name for p in survey_folders() if p.name != survey.name]
    if not others:
        st.info("Add a second survey of the same forest to the data folder to compare.")
        return
    if survey.dsm is None:
        st.error("The reference survey has no surface model (DSM), so trees can't be compared.")
        return

    with st.form("compare_settings"):
        c1, c2, c3 = st.columns([2, 1, 1])
        other = c1.selectbox("Survey to check (B)", others,
                             help=f"Compared with **{survey.name}** (A, the sidebar survey), at A's cell size.")
        radius = c2.slider("Same tree if tops are closer than (m)", 0.5, 5.0, compare.MATCH_RADIUS_M, 0.25,
                           help="Starting value — adjustable. Applied after the sideways shift is removed.")
        top = c3.slider("Top-risk list size", 5, 50, compare.TOP_N, 5, help="Starting value — adjustable.")
        go_run = st.form_submit_button("Run comparison", type="primary")
    st.caption(f"**A (reference):** {survey.name} · **cell size:** {survey.settings['cell_size'] * 100:g} cm. "
               "Trees are found in each survey separately with the Tree hazard page's starting values.")
    files_b = survey_mod.find_files(DATA_ROOT / other)
    cells = survey_panel.estimated_cells(files_b["dtm"], survey.settings["cell_size"]) if files_b["dtm"] else 0
    if cells > survey_panel.MAX_SAFE_CELLS:
        st.warning(f"{other} has about {cells / 1e6:.0f} million cells at this cell size: it may need a lot of "
                   "memory. Choose a coarser cell size in the sidebar if the computer struggles.")
    if not go_run and st.session_state.get("compare_last") != (survey.key, other, radius, top):
        st.info("Press **Run comparison**. The first run finds the trees in both surveys (up to a few minutes).")
        return
    st.session_state["compare_last"] = (survey.key, other, radius, top)

    try:
        with st.spinner(f"Preparing {other}..."):
            b = load_other(other, survey.settings)
        if b.dsm is None:
            st.error(f"{other} has no surface model (DSM), so its trees can't be found.")
            return
        with st.spinner("Finding trees in both surveys..."):
            trees_a = latest_or_starting_result(trees_app, survey).raw["trees"]
            trees_b = latest_or_starting_result(trees_app, b).raw["trees"]
        with st.spinner("Lining the surveys up and comparing..."):
            r = run_comparison(survey.key, b.key, radius, top, survey, b, trees_a, trees_b)
    except Exception as err:  # show the problem instead of crashing the page
        st.error(f"Could not compare: {err}")
        return

    t, g, al = r["trees"], r["ground"]["stats"], r["alignment"]
    h = t["height"]
    show_metrics({
        "Shared area": f"{r['shared_ha']:.2f} ha",
        "Sideways shift of B": f"{al['shift_m']:.2f} m",
        "Ground model RMS": f"{g['rmse']:.2f} m",
        "Trees found in both": f"{t['matched']} of {t['trees_a']}",
        "Tree height B - A": f"{h['mean']:+.2f} m" if t["matched"] else "–",
        "Height RMS": f"{h['rmse']:.2f} m" if t["matched"] else "–",
        "Risk order agreement": f"{t['hazard_rank_correlation']:.2f}" if np.isfinite(t["hazard_rank_correlation"]) else "–",
        f"Top {t['top_n']} overlap": f"{t['top_overlap'] * 100:.0f}%" if np.isfinite(t["top_overlap"]) else "–",
        "Same risk group": f"{t['same_group_share'] * 100:.0f}%" if np.isfinite(t["same_group_share"]) else "–",
        "Only in B": f"{t['only_b']}",
    })
    lines = compare.sentences(r, survey.name, other)
    for line in lines:
        st.markdown(f"- {line}")
    for w in al.get("warnings", []):  # (worded for the storm check, which shares the alignment step)
        st.warning(w.replace("detect small damage", "trust small differences"), icon="⚠️")
    st.caption("Risk order agreement is the Spearman rank correlation of the matched trees' hazard scores "
               "(1 = same order, 0 = unrelated). Absolute heights are not trusted, so the ground models' offset "
               "and tilt are removed before comparing; the sideways shift is reported, then removed.")

    part = st.segmented_control("Show", ["Ground model", "Tree heights", "Matched trees"], default="Ground model",
                                key="compare_part") or "Ground model"
    if part == "Ground model":
        st.markdown("**Ground model difference, open ground vs under canopy** (B - A, meters)")
        st.dataframe(r["ground"]["table"].round(3), hide_index=True)
        limit = max(2 * g["le90"], 0.1) if np.isfinite(g["le90"]) else 1.0
        st.plotly_chart(difference_map(r["ground"]["diff"], survey.dtm.transform, limit), width="stretch",
                        key="compare_diff")
        st.caption("Red: B's ground is higher than A's; blue: lower. Grey/empty: only one survey has data there.")
    elif part == "Tree heights":
        if t["matched"]:
            st.plotly_chart(height_scatter(t["table"], survey.name, other), width="stretch", key="compare_heights")
            st.caption("Points below the dashed line: B shows the tree shorter than A. A close-to-ground camera may "
                       "not see the treetops, which makes heights read low.")
        else:
            st.info("No trees were matched.")
    else:
        show_table(t["table"].round(2), "Trees found in both surveys", head=50, key="compare_table")

    st.divider()
    saved = validation.read_result(WORK_DIR, RESULTS_FILE) or {}
    if saved:
        st.caption(f"Saved comparison: **{saved.get('survey_b', '?')}** against **{saved.get('survey_a', '?')}** at "
                   f"{saved.get('cell_size_m', 0) * 100:g} cm. Viewing does not change it.")
    if st.button(f"Save this comparison ({other} against {survey.name})", key="save_compare"):
        validation.save_result(WORK_DIR, RESULTS_FILE, {}, lines,
                               {**compare.summary_numbers(r), "survey_a": survey.name, "survey_b": other,
                                "cell_size_m": survey.settings["cell_size"], "match_radius_m": radius, "top_n": top},
                               data_source="real")
        st.success(f"Saved to {RESULTS_FILE}. Add the result to docs/accuracy_log.md.")
    st.caption(DISCLAIMER)
