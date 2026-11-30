"""Printable field booklets (blind tree check, check plots, storm confirmation).

No Streamlit here, so the booklets can be made by a script and tested. Every
card shows a 40 m x 40 m photo crop around the spot (north up, north arrow,
10 m scale bar) and the position, and NOTHING about what the app predicted.
Two cards fit on one printed page (one per half page).
"""

import base64
from io import BytesIO

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from terrain.validation import DEFECT_COLUMNS  # noqa: E402

PRINT_STYLE = (
    "<style>body{font-family:sans-serif;margin:0}"
    "@page{size:letter;margin:10mm}"
    ".card{box-sizing:border-box;height:128mm;padding:4mm;border:1px solid #888;margin-bottom:4mm;"
    "page-break-inside:avoid;break-inside:avoid;display:flex;gap:5mm}"
    ".card:nth-of-type(2n){page-break-after:always;break-after:page}"
    ".card img{height:118mm;width:118mm;object-fit:contain}"
    ".info{flex:1;font-size:12px}.info h2{margin:0 0 2mm 0;font-size:22px}"
    "table.form{border-collapse:collapse;width:100%}table.form td{border:1px solid #999;padding:2px 4px;height:16px}"
    ".intro{page-break-after:always;break-after:page}</style>"
)


def crop_window(transform, shape, x, y, size_m=40.0):
    """Rows and columns (r0, r1, c0, c1) of a size_m x size_m square centered on map point (x, y),
    cut off at the map edge. Row = (y - top) / cell height; column = (x - left) / cell width."""
    cell = abs(transform.a)
    r, c = int((y - transform.f) / transform.e), int((x - transform.c) / transform.a)
    half = int(round(size_m / 2 / cell))
    return max(r - half, 0), min(r + half, shape[0]), max(c - half, 0), min(c + half, shape[1])


def card_image(background, transform, x, y, crowns=None, tree_id=None, size_m=40.0, circle_m=None, dpi=150) -> str:
    """The photo crop as a base64 JPEG: crown outlined in yellow (or a circle for a plot),
    north arrow and 10 m scale bar. background = rows x cols x 3 colors from 0 to 1."""
    cell = abs(transform.a)
    r0, r1, c0, c1 = crop_window(transform, background.shape[:2], x, y, size_m)
    r, c = int((y - transform.f) / transform.e), int((x - transform.c) / transform.a)
    fig, ax = plt.subplots(figsize=(4, 4))
    extent = (0, (c1 - c0) * cell, 0, (r1 - r0) * cell)
    ax.imshow(np.clip(background[r0:r1, c0:c1], 0, 1), extent=extent, interpolation="bilinear")
    if crowns is not None and tree_id is not None:
        ax.contour(np.flipud(crowns[r0:r1, c0:c1] == tree_id), levels=[0.5], colors="#ffd400", linewidths=1.5,
                   extent=extent)
    if circle_m:
        ang = np.linspace(0, 2 * np.pi, 90)
        ax.plot((c - c0) * cell + circle_m * np.cos(ang), (r1 - r) * cell + circle_m * np.sin(ang), color="#ffd400", lw=1.8)
    w, h = extent[1], extent[3]
    ax.plot([0.05 * w, 0.05 * w + 10], [0.05 * h, 0.05 * h], color="white", linewidth=3)  # 10 m long
    ax.text(0.05 * w + 5, 0.08 * h, "10 m", color="white", ha="center", fontsize=8, weight="bold")
    ax.annotate("N", xy=(0.92 * w, 0.95 * h), xytext=(0.92 * w, 0.80 * h), color="white", ha="center", fontsize=10,
                weight="bold", arrowprops=dict(arrowstyle="-|>", color="white", lw=2))
    ax.axis("off")
    fig.subplots_adjust(0, 0, 1, 1)
    out = BytesIO()
    fig.savefig(out, format="jpg", dpi=dpi)
    plt.close(fig)
    return base64.b64encode(out.getvalue()).decode()


def sharp_view(ortho_path, crs, crowns, crowns_transform, x, y, size_m=40.0, cell=0.1):
    """A sharper photo for one card: the orthophoto read at `cell` (10 cm) for a size_m square around (x, y),
    instead of the coarser analysis grid. The crown outlines are copied onto the same small grid (each small
    cell takes the crown number of the analysis cell it lies in). Returns (background, transform, crowns)."""
    from rasterio.transform import from_origin

    from terrain import io

    n = int(round(size_m / cell))
    transform = from_origin(x - size_m / 2, y + size_m / 2, cell, cell)  # top-left corner, cell size
    target = io.Raster(data=np.zeros((n, n)), transform=transform, crs=crs)
    background = np.nan_to_num(io.read_rgb_on_grid(ortho_path, target), nan=0.12)
    local = None
    if crowns is not None:
        centers = (np.arange(n) + 0.5) * cell  # distance of each small cell's center from the top-left corner
        rows = ((y + size_m / 2 - centers - crowns_transform.f) / crowns_transform.e).astype(int)
        cols = ((x - size_m / 2 + centers - crowns_transform.c) / crowns_transform.a).astype(int)
        inside_r = (rows >= 0) & (rows < crowns.shape[0])
        inside_c = (cols >= 0) & (cols < crowns.shape[1])
        local = np.zeros((n, n), dtype=crowns.dtype)
        local[np.ix_(inside_r, inside_c)] = crowns[np.ix_(rows[inside_r], cols[inside_c])]
    return background, transform, local


def _view(view, background, transform, crowns, x, y, size_m=40.0):
    """The picture for one card: from view(x, y, size_m) if given (sharper photo), else the whole-map arrays."""
    return view(x, y, size_m) if view is not None else (background, transform, crowns)


def _page(title, intro, cards):
    return (f"<html><head><meta charset='utf-8'><title>{title}</title>{PRINT_STYLE}</head><body>"
            f"<div class='intro'><h1>{title}</h1>{intro}</div>" + "".join(cards) + "</body></html>")


def tree_booklet_html(key, sheet, background, transform, crowns, view=None) -> str:
    """Blind field check booklet: one card per code, in the SHEET's (shuffled) order.

    Cards are matched to the key by code, never by row order, so the order of the
    booklet can't give away which group a tree is in.
    """
    by_code = key.set_index("code")
    cards = []
    for _, s in sheet.iterrows():
        k = by_code.loc[s["code"]]
        bg, tr, cr = _view(view, background, transform, crowns, k["x"], k["y"])
        img = card_image(bg, tr, k["x"], k["y"], cr, int(k["tree"]))
        bearing = (f"{s['trail_distance_m']:.0f} m at {s['trail_bearing_deg']:.0f}° from the nearest trail point"
                   if np.isfinite(float(s["trail_distance_m"])) else "no trail found nearby")
        rows = "".join(f"<tr><td>{c.replace('_', ' ')}</td><td>y / n</td></tr>" for c in DEFECT_COLUMNS)
        cards.append(
            f"<div class='card'><img src='data:image/jpeg;base64,{img}'><div class='info'><h2>Code {int(s['code'])}</h2>"
            f"<p>{s['latitude']:.6f}, {s['longitude']:.6f}<br>{bearing}</p>"
            "<table class='form'><tr><td>status (found / not_found / inaccessible)</td><td></td></tr>"
            "<tr><td>observed height (m, clinometer)</td><td></td></tr>" + rows +
            "<tr><td>notes</td><td></td></tr></table></div></div>")
    intro = ("<p>The tree is outlined in yellow on a 40 m x 40 m photo, north up, with a 10 m scale bar. Nothing about "
             "what the app predicted is shown, on purpose.</p><p><b>Record what you see BEFORE checking anything in "
             "the app.</b> Copy your answers into field_sheet.csv afterwards.</p>")
    return _page("Blind field check", intro, cards)


def plot_booklet_html(plots, background, transform, view=None) -> str:
    """Detection check plot cards: the plot circle on the photo and a blank for the count."""
    cards = []
    for _, pl in plots.iterrows():
        size = max(40.0, 3 * pl["radius_m"])
        bg, tr, _ = _view(view, background, transform, None, pl["x"], pl["y"], size)
        img = card_image(bg, tr, pl["x"], pl["y"], size_m=size, circle_m=pl["radius_m"])
        cards.append(f"<div class='card'><img src='data:image/jpeg;base64,{img}'><div class='info'><h2>Plot {pl['plot_id']}</h2>"
                     f"<p>{pl['latitude']:.6f}, {pl['longitude']:.6f} · radius {pl['radius_m']:g} m</p>"
                     "<p>Trees over 10 m with the trunk inside the circle: ______</p><p>notes:</p></div></div>")
    return _page("Detection check plots", "<p>Count every tree taller than 10 m whose trunk is inside the circle. "
                 "Use a tape from the center to check trees near the edge.</p>", cards)


def storm_booklet_html(key, sheet, background, transform, crowns, storm_name: str) -> str:
    """Storm field confirmation cards (BEFORE-storm photo), matched by code."""
    by_code = key.set_index("code")
    cards = []
    for _, s in sheet.iterrows():
        k = by_code.loc[s["code"]]
        img = card_image(background, transform, k["x"], k["y"], crowns, int(k["tree"]))
        where = f"{s['latitude']:.6f}, {s['longitude']:.6f}" if "latitude" in s else ""
        cards.append(f"<div class='card'><img src='data:image/jpeg;base64,{img}'><div class='info'><h2>Code {int(s['code'])}</h2>"
                     f"<p>{where}</p><p>status: ______<br>damage: ______<br>fall azimuth: ____°</p></div></div>")
    intro = ("<p>Photos are from BEFORE the storm. The tree is outlined in yellow. storm_damage: none / branches / top "
             "broken / fallen / uprooted. Fall azimuth: phone compass, standing at the roots and pointing at the top.</p>")
    return _page(f"Storm field check: {storm_name}", intro, cards)
