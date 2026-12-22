"""Every setting for reported depths (plan 09): one home, imported everywhere.

A reported depth is a snow depth at a sno-park that someone on the ground
wrote into their page. It is read by fixed patterns (reported_depth.py),
never by Claude, kept in state/reported_depths.json (reports.py), and used
by the carry forward rule (park_depth.py). The sources and their terms are
in docs/Data-sources.md.
"""

from dataclasses import dataclass
from enum import StrEnum

from pipeline.settings import (
    MSHI_CONDITIONS_URL,
    NOTE_SOURCES,
    PARK_LONE_BUTTE,
    PARK_MARBLE,
    TextWindow,
)

# --- The rule (park_depth.py) -----------------------------------------------

# A report older than this many days is not used (plan 09, the rule).
REPORT_MAX_AGE_DAYS = 7
# A report is not used when the formula estimate moved this much or more,
# either way, between the report's date and now.
REPORT_MAX_CHANGE_IN = 6.0
# Reports dated within this many days of today are listed in the basis, used
# or not, so the page can say why one was not used.
REPORT_LIST_DAYS = 30
# msh-check warns when a reported depth sits further from the formula on its
# day than this many typical errors: likely a misread pattern (plan 09, E).
REPORT_GAP_TYPICAL_ERRORS = 2
NUMBER_DECIMALS = 1

# --- The state log (reports.py) ---------------------------------------------

REPORTED_DEPTHS_FILE = "reported_depths.json"
# A page that can't be read is logged with this much of the text it saw.
LOG_WINDOW_CHARS = 300


class ReportSource(StrEnum):
    """Who wrote the reported depth. The order here breaks ties between sources."""

    FOREST_SERVICE = "forest_service"
    MSHI = "mshi"


class ReportStatus(StrEnum):
    """Why a report was or was not used, checked in the order of park_depth.carry_forward."""

    USED = "used"
    OLDER = "older"
    TOO_OLD = "too_old"
    NO_FORMULA = "no_formula"
    CHANGED = "changed"


class Way(StrEnum):
    """How the number the page shows was worked out."""

    REPORT = "report"
    FORMULA = "formula"


class ReportField(StrEnum):
    """state/reported_depths.json, and data.json's reported_depths list."""

    REPORTS = "reports"
    SOURCE = "source"
    PARK = "park"
    DATE = "date"
    DEPTH_IN = "depth_in"
    PHRASE = "phrase"
    URL = "url"
    SEEN_UTC = "seen_utc"


class ParkDataField(StrEnum):
    """The keys plan 09 adds to each sno-park in data.json (parks.<key>)."""

    BASIS = "basis"
    REPORTED_DEPTHS = "reported_depths"


class BasisField(StrEnum):
    """A sno-park's basis in data.json. update.py adds STATIONS; park_depth.py never writes it."""

    WAY = "way"
    FORMULA_IN = "formula_in"
    STATIONS = "stations"
    LEFT_OUT = "left_out"  # plan 16: only when a newest depth was refused
    REPORTS = "reports"


class BasisStationField(StrEnum):
    """Each station in a basis's STATIONS list (written by update.py)."""

    KEY = "key"
    NAME = "name"
    DEPTH_IN = "depth_in"
    TIME_UTC = "time_utc"


class BasisReportField(StrEnum):
    """Each report in a basis's REPORTS list, beside its ReportField names."""

    FORMULA_THEN_IN = "formula_then_in"
    CHANGE_IN = "change_in"
    STATUS = "status"


# --- The pages read ---------------------------------------------------------

FOREST_SERVICE_MARBLE_URL = (
    "https://www.fs.usda.gov/r06/giffordpinchot/recreation/sno-park-marble-mountain"
)
FOREST_SERVICE_LONE_BUTTE_URL = (
    "https://www.fs.usda.gov/r06/giffordpinchot/recreation/sno-park-lone-butte"
)


class DateStyle(StrEnum):
    """How a page dates its report."""

    LINE_PREFIX = "a line starting MM/DD/YYYY:"
    LAST_UPDATE = "Last update: Month D, YYYY"


@dataclass(frozen=True)
class ReportPage:
    source: ReportSource
    url: str
    date_style: DateStyle
    park: str | None  # the page's own sno-park; None when the sentence must name it
    window: TextWindow | None = None


# The Institute's report, cut as the notes step cuts it: from its date to its
# climbing route section, which quotes NWAC (ADR-0002).
MSHI_WINDOW = next(
    spec.window for spec in NOTE_SOURCES if spec.fetch_url == MSHI_CONDITIONS_URL and spec.window
)

REPORT_PAGES: tuple[ReportPage, ...] = (
    ReportPage(
        ReportSource.FOREST_SERVICE, FOREST_SERVICE_MARBLE_URL, DateStyle.LINE_PREFIX, PARK_MARBLE
    ),
    ReportPage(
        ReportSource.FOREST_SERVICE,
        FOREST_SERVICE_LONE_BUTTE_URL,
        DateStyle.LINE_PREFIX,
        PARK_LONE_BUTTE,
    ),
    ReportPage(
        ReportSource.MSHI, MSHI_CONDITIONS_URL, DateStyle.LAST_UPDATE, None, window=MSHI_WINDOW
    ),
)

# How a sentence names each sno-park, lower case, for pages that cover more
# than one place.
PARK_NAMES: dict[str, tuple[str, ...]] = {
    PARK_MARBLE: ("marble",),
    PARK_LONE_BUTTE: ("lone butte",),
}
# A sentence with one of these gives a SNOTEL station's depth, not a sno-park's,
# even under a sno-park's heading. The stations are the mountain config's
# (tests/test_reported_depth.py holds the two together).
STATION_WORDS: tuple[str, ...] = (
    "snotel",
    "june lake",
    "pepper creek",
    "swift creek",
    "spencer meadow",
    "surprise lakes",
    "sheep canyon",
    "spirit lake",
)

# --- Reading a depth (reported_depth.py) ------------------------------------

INCHES_PER_FOOT = 12.0
# No sno-park here comes near 20 feet; a bigger number is something else,
# such as an elevation.
REPORT_MAX_DEPTH_IN = 240.0
# A Forest Service dated line is read up to the next dated line, or this far.
ENTRY_MAX_CHARS = 600

# Words before an amount that keep it a reading, and stay in the phrase.
QUALIFIERS = ("about", "around", "roughly", "approximately", "currently")
# Words before an amount that make it a bound, not a depth: refused.
BOUNDS = ("less than", "more than", "over", "under", "up to", "at least", "at most")
# Words between an amount and "snow" that make it new snow, not depth: refused.
NEW_SNOW_WORDS = ("new", "fresh")

# Amounts in words, lower case, longest first so "a foot and a half" wins
# over "a foot". Anything else in words ("a few inches", "a couple of feet")
# is refused: it is not a number.
DEPTH_WORDS: dict[str, float] = {
    "a foot and a half": 18.0,
    "half a foot": 6.0,
    "a foot": 12.0,
    "an inch": 1.0,
}
# Number words that may stand before a unit ("two feet", "six inches").
NUMBER_WORDS: dict[str, float] = {
    "one": 1.0,
    "two": 2.0,
    "three": 3.0,
    "four": 4.0,
    "five": 5.0,
    "six": 6.0,
    "seven": 7.0,
    "eight": 8.0,
    "nine": 9.0,
    "ten": 10.0,
    "eleven": 11.0,
    "twelve": 12.0,
}

# The phrase kept: the qualifier and the amount, then up to this many words
# after it within its sentence, at most PHRASE_MAX_CHARS long.
PHRASE_WORDS_AFTER = 5
PHRASE_MIN_CHARS = 2
PHRASE_MAX_CHARS = 60
