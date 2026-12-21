"""Every setting of the published parts (plan 11, stage A): one home, imported everywhere.

The page's own copy of the part ids and file names is src/lib/dataParts.ts;
the two must stay identical.
"""

import datetime as dt
from enum import StrEnum


class PartId(StrEnum):
    """One published part per source (plan 11, decision 2)."""

    ESTIMATE = "estimate"
    FORECAST = "forecast"
    NOTES = "notes"
    BIVOUAC = "bivouac"
    # Published on its own by msh-satellite, exactly as before plan 11.
    SATELLITE = "satellite"
    # What each SNOTEL station sent, written by its own step, msh-stations
    # (plan 14), not split out of data.json.
    STATIONS = "stations"


# The folder the new parts are published under, beside data.json and
# forecast.json, which keep publishing until the page reads the parts
# (plan 11, decision 6: additive between deploys).
PARTS_DIRECTORY = "parts"

# Each part's path under the bucket's data folder (and the run's out folder).
PART_FILE: dict[PartId, str] = {
    PartId.ESTIMATE: f"{PARTS_DIRECTORY}/estimate.json",
    PartId.FORECAST: f"{PARTS_DIRECTORY}/forecast.json",
    PartId.NOTES: f"{PARTS_DIRECTORY}/notes.json",
    PartId.BIVOUAC: f"{PARTS_DIRECTORY}/bivouac.json",
    PartId.SATELLITE: "satellite.json",
    PartId.STATIONS: f"{PARTS_DIRECTORY}/stations.json",
}

# The parts msh-parts writes, by splitting data.json and forecast.json. The
# satellite view and the station readings are each written by a step of their
# own (msh-satellite, msh-stations), so msh-parts neither writes nor removes them.
SPLIT_PARTS: tuple[PartId, ...] = (
    PartId.ESTIMATE,
    PartId.FORECAST,
    PartId.NOTES,
    PartId.BIVOUAC,
)

# The parts msh-check holds to the data contract before the data job hands
# them to publish: the split parts and the station readings, every part under
# parts/. The satellite view is made and published by a job of its own.
CHECKED_PARTS: tuple[PartId, ...] = (*SPLIT_PARTS, PartId.STATIONS)

# A part whose source is older than this run's estimate by more than this was
# not made by this refresh (plan 11, decision 3). One refresh takes well under
# an hour from the notes job to the estimate; the next starts about ten hours
# after it.
PART_STALE_AFTER = dt.timedelta(hours=2)


class PartField(StrEnum):
    """Fields msh-parts adds to the parts, beside the ones it moves."""

    # When this refresh produced the part, read from the stamp of the step
    # that made its content (plan 11, decision 3). msh-stations writes the
    # same field into its own part, from its own clock.
    REFRESHED_UTC = "refreshed_utc"
    # In the estimate: the refreshed_utc of the forecast part whose model
    # ranges the projection ranges were built from (plan 11, decision 7).
    FORECAST_REFRESHED_UTC = "forecast_refreshed_utc"
    # In the notes part: state/notes.json and state/forecasters.json, as they are.
    REPORTS = "reports"
    FORECASTERS = "forecasters"


class RefreshField(StrEnum):
    """Top-level fields of data.json and forecast.json, as update.py and forecast.py write them."""

    GENERATED_UTC = "generated_utc"
    STATIONS = "stations"
    PARKS = "parks"
    NOTES = "notes"
    NOTES_ERROR = "notes_error"
    RUNS = "runs"
    LABELS = "labels"
    ERRORS = "errors"
    NWS = "nws"
    MOUNTAIN = "mountain"
    ACCESS = "access"
    AFD = "afd"
    FORECASTERS = "forecasters"


# Every top-level field of data.json, moved whole and under its own name into
# the part that holds it.
DATA_FIELD_PART: dict[RefreshField, PartId] = {
    RefreshField.STATIONS: PartId.ESTIMATE,
    RefreshField.PARKS: PartId.ESTIMATE,
}

# The same for forecast.json. Its `stations` (model days at each SNOTEL
# station) is read by update.py from forecast.json itself, never by the page,
# and travels with the rest of the forecast.
FORECAST_FIELD_PART: dict[RefreshField, PartId] = {
    RefreshField.RUNS: PartId.FORECAST,
    RefreshField.LABELS: PartId.FORECAST,
    RefreshField.NWS: PartId.FORECAST,
    RefreshField.MOUNTAIN: PartId.FORECAST,
    RefreshField.STATIONS: PartId.FORECAST,
    RefreshField.PARKS: PartId.FORECAST,
    RefreshField.AFD: PartId.FORECAST,
    RefreshField.ACCESS: PartId.BIVOUAC,
}

# Fields forecast.py leaves out when their fetch failed. In the forecast part
# a missing one is written as null, its meaning: "could not be fetched this run".
FORECAST_FIELDS_NULL_WHEN_MISSING: frozenset[RefreshField] = frozenset({RefreshField.AFD})

# The field holding the Bivouac's status, keyed by the mountain's access key.
# forecast.py leaves it out, or (plan 11, stage D) leaves it empty, when the
# Bivouac's page could not be fetched: then no Bivouac part is written this
# run, and the live one stays.
BIVOUAC_FIELD = RefreshField.ACCESS

# Fields in no part, each with why. A field in neither table nor here fails
# the split, so a new field is never dropped without a word.
DATA_FIELDS_DROPPED: dict[RefreshField, str] = {
    RefreshField.GENERATED_UTC: "the estimate's refreshed_utc",
    RefreshField.NOTES: "a copy of state/notes.json, which the notes part takes as it is",
    RefreshField.NOTES_ERROR: "update.py could not read the notes; the notes part reads them",
}
FORECAST_FIELDS_DROPPED: dict[RefreshField, str] = {
    RefreshField.GENERATED_UTC: "the forecast's refreshed_utc",
    RefreshField.FORECASTERS: "a copy of state/forecasters.json, which the notes part takes",
    RefreshField.ERRORS: "raw error text for the run's log; the page reads which models ran",
}
