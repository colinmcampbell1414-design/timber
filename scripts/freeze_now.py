"""Freeze the hazard predictions of a REAL survey NOW, before the next storm.

    python scripts/freeze_now.py                 newest forest survey (forest-large, flown 2026-10-20)
    python scripts/freeze_now.py forest-large

Does exactly what the app's "Freeze predictions now" button does (Storm check page),
with the app's starting values, and adds a placeholder storm entry to
config/storms.yaml so the app shows it. The folder is
results/storms/<storm name>/ with predictions_frozen.csv, settings.json,
frozen_grids.npz and freeze_log.jsonl (SHA-256 fingerprints). If that storm
already has frozen files, nothing is overwritten.
"""

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Survey dates from the GeoTIFF tags (sprint decision D0.3); survey.json has no date yet.
SURVEY_DATES = {"forest": "2026-10-18", "forest-large": "2026-10-20"}


def main(name: str = "forest-large"):
    from terrain import storm, survey
    from terrain.apps import base, trees as trees_app
    from terrain.selfcheck import DefaultWidgets
    from timber_ui.survey_panel import default_cell_cm

    storm_name = f"standing_before_{SURVEY_DATES[name]}"
    out_dir = ROOT / "results" / "storms" / storm.storm_slug(storm_name)
    if storm.verify_frozen(out_dir)["exists"]:
        print(f"Already frozen in {out_dir}; nothing changed.")
        return

    folder = ROOT / "data" / name
    files = survey.find_files(folder)
    cell = default_cell_cm(files["dtm"]) / 100  # the app's starting cell size for this survey
    settings_survey = {"cell_size": cell, "pit_depth": 10.0, "detrend": False}  # app defaults
    s = survey.prepare(folder, cell, 10.0, False, cache_dir=None)
    layers = base.Layers(dtm=s.dtm, dsm=s.dsm, ortho=s.ortho, flow_result=s.flow)
    p = trees_app.params(DefaultWidgets(), {"width_m": s.dtm.shape[1] * cell, "season": survey.read_info(folder)["season"]})
    raw = trees_app.run(layers, p).raw

    # Same grids and settings as the app's freeze button (timber_ui/storm_panel.py).
    grids = {"crowns": raw["crowns"].astype("int32"), "exposure": raw["exposure"].astype("float32"),
             "grid_factor": np.array(raw["grid_factor"])}
    grids.update({f"mask_{k}": v.astype("uint8") for k, v in raw["masks"].items()})
    key = survey.fingerprint(files, cell, 10.0, False)
    settings = {**p, "survey": {"name": name, "key": key, "shape": list(s.dtm.shape), **settings_survey}}
    entry = storm.freeze_predictions(out_dir, raw["trees"], raw["probs"], settings, crs=s.dtm.crs, grids=grids,
                                     note=f"storm: {storm_name} (standing prediction made by scripts/freeze_now.py)",
                                     data_source="real")
    print(f"Frozen {len(raw['trees'])} trees in {out_dir}\nfingerprint {entry['combined']}")

    # Placeholder entry so the Storm check page shows it. Colin fills in the dates, wind and after_survey.
    config = ROOT / "config"
    storms = storm.load_storms(config)
    if not any(x["name"] == storm_name for x in storms):
        storms.append({**storm.STORM_TEMPLATE, "name": storm_name, "before_survey": name,
                       "notes": ("PLACEHOLDER for the next storm. Predictions frozen from this survey on "
                                 f"{entry['frozen_at_utc']} UTC. Do NOT rename this entry (the name is the folder). "
                                 "After the storm: fill in date_start, date_end, weather station, peak gust, wind "
                                 "direction, and after_survey (the new flight's folder).")})
        storm.save_storms(config, storms)
        print("Added the placeholder to config/storms.yaml")


if __name__ == "__main__":
    main(*sys.argv[1:2])
