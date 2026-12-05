"""Survey fault checks (terrain/faults.py) on made-up grids with known answers."""

import numpy as np
import pandas as pd
import rasterio
from rasterio.transform import from_origin

from terrain import faults, survey


def _cone_forest(n=80, cell=0.25):
    """Flat ground, one wide 25 m cone tree in the middle."""
    r, c = np.indices((n, n))
    ground = np.zeros((n, n))
    dist = np.hypot(r - n / 2, c - n / 2) * cell
    chm = np.clip(25 * (1 - dist / 4.0), 0, None)  # 25 m tall, 8 m wide crown
    return ground, ground + chm


def test_a_one_cell_spike_is_found_but_a_real_treetop_is_not():
    ground, dsm = _cone_forest()
    dsm[10, 10] = 30.0  # a single bad cell on open ground
    spikes = faults.spike_mask(dsm, 0.25)
    assert spikes[10, 10] and spikes.sum() == 1


def test_too_tall_ground_above_surface_and_gaps():
    ground, dsm = _cone_forest()
    dsm[5, 5] = 80.0  # 80 m "tree"
    ground[60, 60] = 2.0  # ground 2 m above the surface there
    ground[20:23, 20:23] = np.nan  # a hole inside the map
    ground[0, :] = np.nan  # empty edge row: outside the map, not a gap
    m = faults.grid_faults(ground, dsm, None, 0.25)
    assert m["too tall"][5, 5] and m["too tall"].sum() == 1
    assert m["ground above surface"][60, 60] and m["ground above surface"].sum() == 1
    assert m["gap in ground model"].sum() == 9 and not m["gap in ground model"][0].any()
    table = faults.fault_table(m, ground, dsm, 0.25)
    row = table.set_index("fault").loc["too tall"]
    assert row["cells"] == 1 and np.isclose(row["area (m²)"], 0.0625) and "80.0 m" in row["worst"]


def test_photo_and_pit_faults():
    ground, dsm = _cone_forest()
    ortho = np.full(ground.shape + (3,), 0.5)
    ortho[30:32, 30:32] = np.nan
    pits = np.zeros(ground.shape, dtype=bool)
    pits[50, 50] = True
    m = faults.grid_faults(ground, dsm, ortho, 0.25, pits)
    assert m["no photo"].sum() == 4 and m["ground pit (repaired)"].sum() == 1


def test_trees_near_a_fault_are_flagged_and_others_are_not():
    ground, dsm = _cone_forest()
    m = {"surface spike": np.zeros(ground.shape, dtype=bool)}
    m["surface spike"][10, 10] = True
    trees = pd.DataFrame({"row": [12, 70], "col": [10, 70]})  # 0.5 m and far from the spike
    flags = faults.tree_flags(trees, m, 0.25, radius_m=1.0)
    assert flags.tolist() == ["surface spike", ""]


def test_pack_and_unpack_give_back_the_same_grids():
    m = {"a": np.random.default_rng(0).random((7, 13)) > 0.5}
    back = faults.unpack(faults.pack(m))
    assert np.array_equal(back["a"], m["a"])


def test_result_warnings_flag_impossible_heights():
    trees = pd.DataFrame({"height": [20.0, 60.0, 15.0], "class": ["low", "high", "moderate"],
                          "fall_dir": [10.0, 120.0, 250.0], "downhill_dir": [0.0, 90.0, 180.0]})
    notes = faults.result_warnings(trees, area_ha=0.01)
    assert any("taller than 50 m" in n for n in notes)


def _write(path, data, crs="EPSG:32618", nodata=-9999.0):
    with rasterio.open(path, "w", driver="GTiff", width=data.shape[1], height=data.shape[0], count=1,
                       dtype="float32", crs=crs, transform=from_origin(500000, 4000000, 0.1, 0.1),
                       nodata=nodata) as dst:
        dst.write(data.astype("float32"), 1)


def test_file_checks_find_degrees_missing_files_and_no_nodata(tmp_path):
    _write(tmp_path / "x-dtm.tif", np.zeros((20, 20)), crs="EPSG:4326", nodata=None)
    files = survey.find_files(tmp_path)
    checks = faults.file_checks(files, {"date": "", "season": "leaf-off"}, 0.1, 30e6)
    names = {c["check"]: c["level"] for c in checks}
    assert names["DSM missing"] == "error" and names["Photo missing"] == "warning"
    assert names["DTM in degrees"] == "error"
    assert names["DTM has no no-data value"] == "warning"
    assert names["Missing flight date"] == "info"


def test_prepared_survey_keeps_the_pit_map_after_saving(tmp_path):
    data = np.full((60, 60), 100.0)
    data[30, 30] = 70.0  # a 30 m pit
    folder = tmp_path / "s"
    folder.mkdir()
    _write(folder / "s-dtm.tif", data)
    first = survey.prepare(folder, None, 10.0, False, cache_dir=tmp_path / "cache")
    again = survey.prepare(folder, None, 10.0, False, cache_dir=tmp_path / "cache")
    assert again.from_cache and first.pits[30, 30] and np.array_equal(first.pits, again.pits)
