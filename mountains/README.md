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
| `points`            | Every place the models are read at, in order, with its NWS grid cell (`null` to look it up each run). The forecast reads the stations too, after these                                                                                                                                                        |
| `levels`            | The mountain forecast's elevations, in order; the first is the summit. `season` is `winter` or `summer` for a base used only then, `null` for the rest                                                                                                                                                        |
| `stations`          | The SNOTEL stations, in the order the data lists them, with the NOAA NOHRSC id used when NRCS AWDB fails (`null` if NOHRSC does not carry it)                                                                                                                                                                 |
| `parks`             | The sno-parks, the first being the main page's. Each has a point and its fitted `estimate`                                                                                                                                                                                                                    |
| `parks[].estimate`  | `parts`: each part is a list of formulas, tried in order, the first whose stations all have a depth is used; the estimate is the mean of the parts worked out, never below zero. `outcomes`: the method and typical error for every combination of formulas used. `fit` says what the formulas were fitted to |
| `access` (optional) | A Forest Service page whose status says whether the climbing season base is open                                                                                                                                                                                                                              |

## Choices in mt-st-helens.json

JSON holds no comments, so the reasons live here.

- Lone Butte's `nws_grid` is `PQR/143,122`, not the `PQR/144,123` that api.weather.gov answers for its coordinates: 143,122's ground is 3,077 ft, 83 ft below the sno-park's 3,160 ft, against 3,635 ft (Q-0016). The setup script flags any base whose own cell is more than 300 ft off and names the neighbor closest in height.
- The Bivouac's `nws_grid` is `null`, so each refresh looks it up and gets Marble Mountain's cell (2,710 ft, 990 ft below it). Open as Q-0017.

A new mountain's config is drafted by `scripts/mountain-setup.py` (plan 08, stage C) and finished by the checklist in its `setup-report.md`. Every source a config makes the pipeline fetch needs its row in `docs/Data-sources.md` first.

Changing a number in `mt-st-helens.json` changes the page: `pipeline/tests/test_golden.py` pins forecast.json and data.json byte for byte and will fail, which is the point. Such a change goes through a plan (CLAUDE.md), with new goldens.
