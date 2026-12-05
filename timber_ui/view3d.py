"""3D view: the surface model (DSM) with the photo's colors draped on it, around a tree or a spot.

Works for every survey (high drone or close-to-ground). Only a box around the
chosen spot is drawn, shrunk to at most MAX_CELLS across, so it stays fast.
Tree tops are drawn as dots colored by risk group, and each tree's most likely
fall direction as a line on the ground as long as the tree is tall.
"""

import numpy as np
import plotly.graph_objects as go
import streamlit as st

from terrain.apps import trees as trees_app
from timber_ui.analysis_page import latest_or_starting_result
from timber_ui.style import DISCLAIMER

MAX_CELLS = 250  # most cells drawn along one side of the box (250 x 250 = 62,500 points)
GROUP_COLORS = {"high": "#d7301f", "moderate": "#fc8d59", "low": "#91cf60"}


def grid_mesh(z: np.ndarray):
    """Triangles for a grid of heights, for Plotly's Mesh3d.

    Each square of 4 neighboring cells becomes 2 triangles. Squares that touch a
    cell with no data (NaN) are left out, so holes stay holes.
    Returns (i, j, k): the three corner numbers of every triangle (cells are
    numbered row by row).
    """
    rows, cols = z.shape
    n = np.arange(rows * cols).reshape(rows, cols)
    tl, tr, bl, br = n[:-1, :-1], n[:-1, 1:], n[1:, :-1], n[1:, 1:]  # corners of each square
    ok = np.isfinite(z)
    keep = (ok[:-1, :-1] & ok[:-1, 1:] & ok[1:, :-1] & ok[1:, 1:]).ravel()
    tl, tr, bl, br = (v.ravel()[keep] for v in (tl, tr, bl, br))
    i = np.concatenate([tl, tr])
    j = np.concatenate([bl, bl])
    k = np.concatenate([tr, br])
    return i, j, k


def crop_box(raster_data, transform, cx, cy, size_m):
    """Rows/columns of a square box of side size_m centered on (cx, cy), clipped to the map."""
    cell = abs(transform.a)
    half = int(round(size_m / 2 / cell))
    c = int((cx - transform.c) / transform.a)
    r = int((cy - transform.f) / transform.e)
    rows, cols = raster_data.shape
    return slice(max(r - half, 0), min(r + half, rows)), slice(max(c - half, 0), min(c + half, cols))


def figure_3d(surface, dtm, ortho, transform, cx, cy, size_m, trees=None, exaggeration=1.0, height=650):
    """The Plotly 3D figure. Coordinates are meters from the box center (east, north, up)."""
    rs, cs = crop_box(surface, transform, cx, cy, size_m)
    step = max(1, int(np.ceil(max(rs.stop - rs.start, cs.stop - cs.start) / MAX_CELLS)))
    z = surface[rs, cs][::step, ::step]
    ground = dtm[rs, cs][::step, ::step]
    if not np.isfinite(z).any():
        return None
    cell = abs(transform.a) * step
    r_idx, c_idx = np.indices(z.shape)
    x0 = transform.c + (cs.start + 0.5) * abs(transform.a) - cx  # meters east of the center
    y0 = transform.f - (rs.start + 0.5) * abs(transform.a) - cy  # meters north of the center
    x, y = x0 + c_idx * cell, y0 - r_idx * cell
    base = float(np.nanmin(ground)) if np.isfinite(ground).any() else float(np.nanmin(z))
    i, j, k = grid_mesh(z)

    if ortho is not None:
        rgb = np.nan_to_num(ortho[rs, cs][::step, ::step], nan=0.3)
        colors = [f"rgb({r},{g},{b})" for r, g, b in (np.clip(rgb.reshape(-1, 3), 0, 1) * 255).astype(int)]
        mesh = go.Mesh3d(x=x.ravel(), y=y.ravel(), z=np.nan_to_num(z - base).ravel(), i=i, j=j, k=k,
                         vertexcolor=colors, hoverinfo="skip", name="surface", flatshading=False,
                         lighting=dict(ambient=0.9, diffuse=0.3, specular=0.0))
    else:
        mesh = go.Mesh3d(x=x.ravel(), y=y.ravel(), z=np.nan_to_num(z - base).ravel(), i=i, j=j, k=k,
                         intensity=np.nan_to_num(z - base).ravel(), colorscale="Greens", showscale=False,
                         hoverinfo="skip", name="surface")
    fig = go.Figure([mesh])

    if trees is not None and len(trees):
        t = trees[(np.abs(trees["x"] - cx) <= size_m / 2) & (np.abs(trees["y"] - cy) <= size_m / 2)]
        for group, color in GROUP_COLORS.items():
            g = t[t["class"] == group]
            if not len(g):
                continue
            gr, gc = ((g["y"] - transform.f) / transform.e).astype(int), ((g["x"] - transform.c) / transform.a).astype(int)
            ground_z = np.nan_to_num(dtm[gr.clip(0, dtm.shape[0] - 1), gc.clip(0, dtm.shape[1] - 1)], nan=base) - base
            top_z = ground_z + g["height"].to_numpy()
            fig.add_trace(go.Scatter3d(
                x=g["x"] - cx, y=g["y"] - cy, z=top_z + 0.5, mode="markers", name=f"{group} risk",
                marker=dict(size=5, color=color, line=dict(width=1, color="black")),
                text=[f"Tree {int(n)}: {h:.1f} m, {group}, likely falls {w}"
                      for n, h, w in zip(g["tree"], g["height"], g["fall_dir_word"])], hoverinfo="text"))
            # Fall line: from the trunk along the most likely fall direction, as long as the tree is tall.
            # Compass bearing: 0 = north, 90 = east, so east = sin, north = cos.
            ang = np.radians(g["fall_dir"].to_numpy())
            ex, ny = np.sin(ang) * g["height"].to_numpy(), np.cos(ang) * g["height"].to_numpy()
            lx, ly, lz = [], [], []
            half = size_m / 2
            for x1, y1, z1, dx, dy in zip(g["x"] - cx, g["y"] - cy, ground_z, ex, ny):
                # Stop the line at the edge of the box (keep the fraction t of it that is inside).
                frac = 1.0
                for start, step in ((x1, dx), (y1, dy)):
                    if step > 0:
                        frac = min(frac, (half - start) / step)
                    elif step < 0:
                        frac = min(frac, (-half - start) / step)
                dx, dy = dx * max(frac, 0.0), dy * max(frac, 0.0)
                lx += [x1, x1 + dx, None]
                ly += [y1, y1 + dy, None]
                lz += [z1 + 0.3, z1 + 0.3, None]
            fig.add_trace(go.Scatter3d(x=lx, y=ly, z=lz, mode="lines", line=dict(color=color, width=4),
                                       name=f"{group}: fall line", hoverinfo="skip"))

    span = max(float(np.nanmax(x) - np.nanmin(x)), float(np.nanmax(y) - np.nanmin(y)), 1.0)
    zspan = float(np.nanmax(z) - base) if np.isfinite(z).any() else 1.0
    fig.update_layout(
        template="plotly_dark", height=height, margin=dict(l=0, r=0, t=30, b=0),
        legend=dict(orientation="h", y=1.02),
        scene_camera=dict(eye=dict(x=0.9, y=-1.2, z=0.8)),
        scene=dict(xaxis_title="East (m)", yaxis_title="North (m)", zaxis_title="Height above lowest ground (m)",
                   aspectmode="manual",
                   aspectratio=dict(x=float(np.nanmax(x) - np.nanmin(x)) / span,
                                    y=float(np.nanmax(y) - np.nanmin(y)) / span,
                                    z=max(zspan * exaggeration / span, 0.05))))
    return fig


def view3d_page(survey):
    st.warning(f"**{DISCLAIMER}**")
    st.title("3D view")
    st.caption("The surface model with the photo draped on it, around one tree or one spot. Drag to turn it, "
               "scroll to zoom.")
    if survey is None:
        st.info("Choose a survey in the sidebar first.")
        return
    if survey.dsm is None:
        st.error("This survey has no surface model (DSM), so there is nothing to show in 3D.")
        return

    asked = st.session_state.setdefault("view3d_find_trees", set())  # surveys where trees were asked for here
    with st.spinner("Finding trees... (up to a minute the first time)"):
        result = latest_or_starting_result(trees_app, survey, run_if_missing=survey.key in asked)
    if result is None:
        st.info("Trees aren't found for this survey yet. Open **Tree hazard** first (its settings are used here), "
                "or find them now with the starting values.")
        if st.button("Find trees with the starting values"):
            asked.add(survey.key)
            st.rerun()
    trees = result.raw["trees"] if result is not None else None

    with st.form("view3d_settings"):
        c1, c2, c3 = st.columns(3)
        if trees is not None and len(trees):
            order = trees.sort_values("priority", ascending=False)
            labels = [f"Tree {int(t)} ({c}, {h:.0f} m)" for t, c, h in zip(order["tree"], order["class"], order["height"])]
            pick = c1.selectbox("Center on", labels, help="Trees are listed from highest priority down.")
            row = order.iloc[labels.index(pick)]
            cx, cy = float(row["x"]), float(row["y"])
        else:
            left, bottom, right, top = survey.dtm.bounds
            cx = c1.number_input("Center: meters east of the left edge", 0.0, right - left, (right - left) / 2) + left
            cy = c1.number_input("Center: meters north of the bottom edge", 0.0, top - bottom, (top - bottom) / 2) + bottom
        size = c2.slider("Box size (m)", 20, 200, 60, 10, help="Bigger boxes are drawn coarser (at most 250 cells across).")
        exag = c3.slider("Height exaggeration", 1.0, 3.0, 1.0, 0.25, help="1 = true shape. Higher makes slopes easier to see.")
        surface_name = c3.radio("Surface", ["Surface model (trees)", "Ground model (bare earth)"], horizontal=True)
        st.form_submit_button("Show", type="primary")

    surface = survey.dsm.data if surface_name.startswith("Surface") else survey.dtm.data
    fig = figure_3d(surface, survey.dtm.data, survey.ortho, survey.dtm.transform, cx, cy, size,
                    trees=trees, exaggeration=exag)
    if fig is None:
        st.warning("No data in this box.")
        return
    st.plotly_chart(fig, width="stretch", key="view3d")
    st.caption("Dots: tree tops colored by risk group. Lines: each tree's most likely fall direction, as long as the "
               "tree is tall. Heights are differences only (the drone's absolute height is not trusted).")
