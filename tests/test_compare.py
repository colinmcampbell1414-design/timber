"""Survey comparison (terrain/compare.py) on made-up forests with known answers."""

import numpy as np
import pandas as pd

from terrain import compare, selfcheck, storm
from terrain.apps import base, trees as trees_app


def _trees(xy, heights, hazards=None, classes=None):
    n = len(xy)
    return pd.DataFrame({"tree": np.arange(1, n + 1), "x": [p[0] for p in xy], "y": [p[1] for p in xy],
                         "height": heights, "hazard": hazards if hazards is not None else np.linspace(1, 0, n),
                         "class": classes if classes is not None else ["low"] * n})


def test_match_trees_pairs_each_tree_once_and_skips_far_ones():
    a = _trees([(0, 0), (10, 0), (20, 0)], [10, 10, 10])
    b = _trees([(0.5, 0), (10.3, 0.4), (50, 50)], [10, 10, 10])
    m = compare.match_trees(a["x"], a["y"], b["x"], b["y"], max_dist_m=2.0)
    assert sorted(zip(m["a"], m["b"])) == [(0, 0), (1, 1)]  # the far tree (50, 50) is not matched
    assert np.isclose(m["dist_m"].max(), 0.5)


def test_match_with_shift_recovers_a_known_offset():
    xy = [(x, y) for x in range(0, 60, 6) for y in range(0, 60, 6)]
    a = _trees(xy, np.full(len(xy), 20.0))
    b = a.copy()
    b["x"] += 1.5  # B is shifted 1.5 m east and 0.7 m south of A
    b["y"] -= 0.7
    m, east, north = compare.match_with_shift(a, b, 0.0, 0.0, max_dist_m=2.0)
    assert len(m) == len(xy)
    assert np.isclose(east, 1.5) and np.isclose(north, -0.7)
    assert m["dist_m"].max() < 1e-9


def test_top_overlap():
    assert compare.top_overlap([5, 4, 3, 2, 1], [5, 4, 3, 2, 1], top=2) == 1.0
    assert compare.top_overlap([5, 4, 3, 2, 1], [1, 2, 3, 4, 5], top=2) == 0.0


def test_trees_outside_the_shared_area_are_not_counted_as_missed():
    """A close-to-ground flight covers only part of the map: trees it never flew over don't count."""
    ground, chm = selfcheck.synthetic_forest()
    t = selfcheck._raster(ground).transform
    a = _trees([(t.c + 10, t.f - 10), (t.c + 90, t.f - 10)], [20, 20])
    b = _trees([(t.c + 10, t.f - 10)], [20])
    shared = np.zeros(ground.shape, dtype=bool)
    shared[:, :100] = True  # only the west half (50 m) is covered by both
    r = compare.tree_agreement(a, b, shared, t)
    assert r["trees_a"] == 1 and r["matched"] == 1 and r["only_a"] == 0


def test_compare_surveys_finds_the_known_shift_offset_missing_trees_and_height_bias():
    """B = A moved 1 m east, ground 3 m higher (absolute height is arbitrary), every
    tree 1 m shorter, and two trees missing. The comparison must find exactly that."""
    ground, chm = selfcheck.synthetic_forest()
    _, chm_b = selfcheck.synthetic_forest(skip=(0, 1))
    chm_b = np.clip(chm_b - 1.0, 0, None)  # each cone loses its top metre
    cell = selfcheck.CELL
    dtm_b = storm.shift_grid(ground + 3.0, -1.0, 0.0, cell)  # shift_grid(-1 m) moves the content 1 m east
    dsm_b = storm.shift_grid(ground + 3.0 + chm_b, -1.0, 0.0, cell)
    a_r, b_dtm, b_dsm = selfcheck._raster(ground), selfcheck._raster(dtm_b), selfcheck._raster(dsm_b)

    p = trees_app.params(selfcheck.DefaultWidgets(), {"width_m": 100, "season": "leaf-off"})
    run_a = trees_app.run(base.Layers(dtm=a_r, dsm=selfcheck._raster(ground + chm), ortho=None), p)
    run_b = trees_app.run(base.Layers(dtm=b_dtm, dsm=b_dsm, ortho=None), p)
    r = compare.compare_surveys({"dtm": ground, "dsm": ground + chm}, {"dtm": dtm_b, "dsm": dsm_b},
                                run_a.raw["trees"], run_b.raw["trees"], a_r.transform, cell)

    al, t = r["alignment"], r["trees"]
    assert abs(al["shift_east_m"] - 1.0) < 0.15 and abs(al["shift_north_m"]) < 0.15
    assert r["ground"]["stats"]["rmse"] < 0.1  # the 3 m offset is removed; the ground is otherwise identical
    assert t["only_a"] == 2 and t["only_b"] == 0  # the two skipped trees
    assert abs(t["shift_east_m"] - 1.0) < 0.3
    assert abs(t["height"]["mean"] + 1.0) < 0.3  # B's trees are 1 m shorter
    assert t["hazard_rank_correlation"] > 0.5
    text = " ".join(compare.sentences(r, "A", "B"))
    assert "2 only in A" in text and "0 only in B" in text


def test_surveys_that_do_not_overlap_are_refused():
    ground, chm = selfcheck.synthetic_forest()
    empty = np.full(ground.shape, np.nan)
    t = selfcheck._raster(ground).transform
    try:
        compare.compare_surveys({"dtm": ground, "dsm": ground + chm}, {"dtm": empty, "dsm": empty},
                                _trees([], []), _trees([], []), t, selfcheck.CELL)
    except ValueError as err:
        assert "hardly overlap" in str(err)
    else:
        raise AssertionError("expected a ValueError")


def test_3d_mesh_leaves_holes_and_makes_two_triangles_per_square():
    from timber_ui.view3d import grid_mesh

    z = np.arange(12, dtype=float).reshape(3, 4)  # 2 x 3 = 6 squares -> 12 triangles
    i, j, k = grid_mesh(z)
    assert len(i) == 12 and max(i.max(), j.max(), k.max()) < z.size
    z[0, 0] = np.nan  # only the top-left square touches this cell
    assert len(grid_mesh(z)[0]) == 10


def test_3d_figure_is_built_for_the_synthetic_forest():
    from timber_ui.view3d import figure_3d

    ground, chm = selfcheck.synthetic_forest()
    r = selfcheck._raster(ground)
    p = trees_app.params(selfcheck.DefaultWidgets(), {"width_m": 100, "season": "leaf-off"})
    t = trees_app.run(base.Layers(dtm=r, dsm=selfcheck._raster(ground + chm), ortho=None), p).raw["trees"]
    t["class"] = ["high", "moderate", "low"] * (len(t) // 3) + ["low"] * (len(t) % 3)  # every group drawn
    cx, cy = float(t["x"].iloc[0]), float(t["y"].iloc[0])
    fig = figure_3d(ground + chm, ground, None, r.transform, cx, cy, 40, trees=t)
    assert fig is not None and fig.data[0].type == "mesh3d"
    assert len(fig.data) == 1 + 3 * 2  # surface + (tree tops, fall lines) for each of the 3 groups
    for line in fig.data[2::2]:  # fall lines stop at the edge of the 40 m box
        xs = [v for v in line.x if v is not None]
        assert max(abs(v) for v in xs) <= 20 + 1e-6
