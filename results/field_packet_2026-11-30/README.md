# Blind field packet (forest-large, predictions frozen 2026-11-30)

**Rule: record what you see BEFORE checking anything in the app.** Don't open the KEEP_HOME folder,
the app's tree map, or the hazard table until every sheet is filled in and saved.

## What to print / bring
- `field_booklet.html`: print it (2 cards per page, 30 pages). Each card has the tree's code, a 40 m photo
  (tree outlined in yellow, north up, 10 m scale bar), GPS position, distance and bearing from the trail,
  and a blank form.
- `plot_booklet.html`: print it (4 plot cards).
- `field_sheet.csv` and `plot_sheet.csv`: on a phone or tablet, or printed. You type the answers into them at home.
- Clinometer (tree heights), 15 m tape (plot radius 12 m), phone with GPS and compass, pencil, flagging tape.
- **Leave KEEP_HOME/ at home.** It holds `field_key.csv` (which code is which tree and its group), which would
  make the check not blind.

## How to fill field_sheet.csv (60 trees, one row per code)
| column | what to write |
|---|---|
| code, latitude, longitude, trail_distance_m, trail_bearing_deg | already filled in: how to find the tree (walk the bearing from the nearest trail point) |
| status | `found`, `not_found` or `inaccessible` |
| observed_height_m | clinometer height in meters (blank if not measured) |
| dead_or_dying_crown | `y` or `n` |
| broken_or_dead_top | `y` or `n` |
| trunk_crack_or_cavity | `y` or `n` |
| root_damage_or_heaving | `y` or `n` |
| lean_over_15deg | `y` or `n` |
| hanging_dead_branches | `y` or `n` |
| undercut_bank | `y` or `n` |
| notes | anything else (species, why not found, ...) |

If the yellow outline is unclear, pick the tallest tree whose trunk is inside the outline and say so in notes.

## How to fill plot_sheet.csv (4 plots, radius 12 m)
Stand at the plot center (GPS), count every tree **taller than 10 m whose trunk is inside 12 m** (tape trees near
the edge), write the number in `field_count_over_10m`.

## Afterwards
In TIMBER: Tree hazard → Field check → "2. Import the filled sheet" (upload `field_sheet.csv` and
`KEEP_HOME/field_key.csv`), and "3. Detection check plots" (upload the filled `plot_sheet.csv`).
Select the survey **forest-large** first.

How this packet was made: `python scripts/make_field_packet.py`. 30 highest-hazard + 30 random low-hazard trees
(lowest third), all taller than 10 m and within 30 m of a trail or road, shuffled, random 4-digit codes, seed 42,
from the FROZEN predictions in results/storms/standing_before_2026_10_20/. The leak check
(`KEEP_HOME/leak_check.json`) confirmed the take-along files have no score, group, height, reasons or tree number.
