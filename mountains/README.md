# mountains

One config per mountain (plan 08, ADR-0017): everything that differs between mountains, and nothing that is the same for all. The file name is the mountain's id, which is also its address on the site (`/peak/mt-st-helens`), its bucket keys and its data paths.

The pipeline reads a config with `pipeline/src/pipeline/mountain_read.py` (into the types in `mountain.py`), and the site with `src/lib/mountainConfig.ts`. Both refuse a file that is not this shape, naming the file and the field. The refresh steps take `--mountain <id>`; until the refresh runs a matrix of mountains (plan 08, stage D) they default to `mt-st-helens` (`DEFAULT_MOUNTAIN` in `pipeline/src/pipeline/settings.py`).

| Field               | Holds                                                                                                                                                                                                                                                                                                         |
| ------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `id`, `name`        | The id (the file's name) and the mountain's name as the page writes it                                                                                                                                                                                                                                        |
| `summit`            | Latitude, longitude and elevation in feet. Sunrise and sunset for the mountain chart are worked out here                                                                                                                                                                                                      |
| `nws_office`        | The NWS forecast office whose Area Forecast Discussion the page quotes                                                                                                                                                                                                                                        |
| `nomads.gfs_box`    | The box asked of the NOMADS grib filter for GFS, longitudes negative west. It must hold every point and station with a grid cell to spare                                                                                                                                                                     |
| `nomads.hrrr_box`   | The same for HRRR                                                                                                                                                                                                                                                                                             |
| `points`            | Every place the models are read at, in order, with the NWS grid cell its forecast comes from (chosen once; see below). The forecast reads the stations too, after these                                                                                                                                       |
| `levels`            | The mountain forecast's elevations, in order; the first is the summit. `season` is `winter` or `summer` for a base used only then, `null` for the rest                                                                                                                                                        |
| `stations`          | The SNOTEL stations, in the order the data lists them, with the NWS grid cell of each one's own forecast and the NOAA NOHRSC id used when NRCS AWDB fails (`null` if NOHRSC does not carry it)                                                                                                                |
| `parks`             | The sno-parks, the first being the main page's. Each has a point and its fitted `estimate`                                                                                                                                                                                                                    |
| `parks[].estimate`  | `parts`: each part is a list of formulas, tried in order, the first whose stations all have a depth is used; the estimate is the mean of the parts worked out, never below zero. `outcomes`: the method and typical error for every combination of formulas used. `fit` says what the formulas were fitted to |
| `access` (optional) | A Forest Service page whose status says whether the climbing season base is open                                                                                                                                                                                                                              |

## Choices in mt-st-helens.json

JSON holds no comments, so the reasons live here.

- Every point's and station's `nws_grid` is chosen once and kept (ADR-0021): the NWS grid cell it sits in, unless that cell's ground is more than 300 ft above or below it, then the neighboring cell closest to its height. The summit keeps its own cell. The refresh never looks a cell up.
- Lone Butte: `PQR/143,122` (3,077 ft), not `PQR/144,123` (3,635 ft), the cell its coordinates fall in (Q-0016).
- Climbers Bivouac: `PQR/134,130` (3,691 ft), not Marble Mountain's `PQR/135,129` (2,710 ft) (Q-0017).
- June Lake: `PQR/136,128` (3,478 ft), not `PQR/135,129`; Swift Creek: `PQR/136,131` (4,446 ft), not `PQR/135,130` (4,003 ft).

A new mountain's config is drafted by `scripts/mountain-setup.py` (plan 08, stage C) and finished by the checklist in its `setup-report.md`. Every source a config makes the pipeline fetch needs its row in `docs/Data-sources.md` first.

Changing a number in `mt-st-helens.json` changes the page: `pipeline/tests/test_golden.py` pins forecast.json and data.json byte for byte and will fail, which is the point. Such a change goes through a plan (CLAUDE.md), with new goldens.
