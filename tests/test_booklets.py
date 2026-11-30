"""The printable field booklets: blind, 40 m crops, one card per code, nothing about the prediction."""

import base64
import re
from io import BytesIO

import numpy as np
import pandas as pd
from PIL import Image
from rasterio.transform import from_origin

from terrain import validation
from timber_ui import booklets

CELL = 0.5
T = from_origin(500000.0, 4000000.0, CELL, CELL)


def _trees(n=40, seed=3):
    rng = np.random.default_rng(seed)
    t = pd.DataFrame({"tree": np.arange(1, n + 1), "x": 500000 + rng.uniform(25, 175, n), "y": 4000000 - rng.uniform(25, 175, n),
                      "height": rng.uniform(11, 30, n), "hazard": rng.uniform(0, 100, n), "fall_dir": 90.0,
                      "reasons": "Tall (25 m)", "latitude": 36.1, "longitude": -76.1,
                      "trail_dist_m": rng.uniform(0, 20, n), "trail_bearing_deg": rng.uniform(0, 360, n)})
    return validation.add_baselines(t)


def test_crop_is_40_m_and_cut_at_the_map_edge():
    r0, r1, c0, c1 = booklets.crop_window(T, (400, 400), 500100.0, 3999900.0, 40.0)
    assert (r1 - r0) * CELL == 40 and (c1 - c0) * CELL == 40
    r0, r1, c0, c1 = booklets.crop_window(T, (400, 400), 500002.0, 3999998.0, 40.0)
    assert r0 == 0 and c0 == 0 and r1 < 80


def test_tree_booklet_is_blind_and_has_one_card_per_code():
    trees = _trees()
    sheet, key = validation.blind_field_sample(trees, n=5)
    crowns = np.zeros((400, 400), dtype=int)
    html = booklets.tree_booklet_html(key, sheet, np.full((400, 400, 3), 0.4), T, crowns)
    codes = re.findall(r"<h2>Code (\d+)</h2>", html)
    assert codes == [str(c) for c in sheet["code"]]  # same (shuffled) order as the sheet
    text = re.sub(r"base64,[A-Za-z0-9+/=]+", "", html).lower()
    for word in ("hazard", "score", "group", "high", "low", "reason", "priority", "tree id"):
        assert not re.search(rf"b{word}b", text), word
    assert "before checking anything in the app" in text and "10 m scale bar" in text
    img = re.search(r"base64,([A-Za-z0-9+/=]+)", html).group(1)
    with Image.open(BytesIO(base64.b64decode(img))) as im:
        assert im.format == "JPEG" and im.size[0] == im.size[1]


def test_booklet_order_does_not_follow_the_key():
    """Cards are matched by code, so even a key sorted by group gives cards in sheet order."""
    sheet, key = validation.blind_field_sample(_trees(), n=5)
    sorted_key = key.sort_values("group")
    html = booklets.tree_booklet_html(sorted_key, sheet, np.full((400, 400, 3), 0.4), T, np.zeros((400, 400), int))
    assert re.findall(r"<h2>Code (\d+)</h2>", html) == [str(c) for c in sheet["code"]]


def test_sharp_view_reads_the_photo_finer_and_keeps_the_crown_in_place(tmp_path):
    """A 1 m photo, red left half / blue right half, and one crown on a 0.5 m grid: the 0.25 m view must show
    red on the left, blue on the right, and the crown in the same map place."""
    import rasterio

    photo = np.zeros((3, 100, 100), dtype=np.uint8)
    photo[0, :, :50] = 255  # red west half
    photo[2, :, 50:] = 255  # blue east half
    path = tmp_path / "ortho.tif"
    with rasterio.open(path, "w", driver="GTiff", width=100, height=100, count=3, dtype="uint8", crs="EPSG:32618",
                       transform=from_origin(500000.0, 4000000.0, 1.0, 1.0)) as dst:
        dst.write(photo)
    crowns = np.zeros((200, 200), dtype=np.int32)
    crowns[80:100, 80:100] = 7  # map x 500040-500050, y 3999950-3999960
    x, y = 500050.0, 3999950.0
    bg, tr, local = booklets.sharp_view(path, "EPSG:32618", crowns, T, x, y, size_m=40.0, cell=0.25)
    assert bg.shape == (160, 160, 3) and tr.a == 0.25
    assert bg[80, 10, 0] > 0.9 and bg[80, 150, 2] > 0.9  # red west, blue east
    rows, cols = np.nonzero(local == 7)
    assert rows.min() == 40 and rows.max() == 79 and cols.min() == 40 and cols.max() == 79  # 10 m = 40 small cells
