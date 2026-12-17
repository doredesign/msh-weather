"""Every setting for the scorecard (plan 10): one home, imported everywhere.

The scorecard measures how far the page's rules were off, against three
actuals: reported depths (is the formula right, does carrying a report
forward work) and fresh station readings (is the projection right). It
changes no number the page shows. These are starting values, to be
revisited at the first retune (plan 10, decision 4).
"""

from enum import StrEnum

SCORECARD_FILE = "scorecard.json"
# Peter's own measurements, kept beside the mountain's config as
# mountains/<id>/observations.json. A mountain without the file has none.
OBSERVATIONS_FILE = "observations.json"

# Dates

# A station reading dated X is the depth at midnight at the end of day X.
# Recorded, not assumed (Q-0021): with the AWDB data API's default (periodRef
# END, which update.py uses), a station's daily SNWD dated X equals its hourly
# reading at 00:00 on the day after X. A projection row dated d is the depth
# at the end of day d, so it is compared with the reading dated d plus this
# many days. A model's snow on day d is compared with the formula's change
# from the reading the day before that one to that one.
ACTUAL_DAY_OFFSET = 0

# Two refreshes a day (the Worker's cron, wrangler.jsonc). The scorecard
# counts a day between the log's first and last that has fewer as missing
# refreshes.
REFRESHES_PER_DAY = 2

# Reports are rounded


class Rounding(StrEnum):
    """How a depth was written, which decides how far off it may be."""

    WORDS_OR_FEET = "words_or_feet"  # "a foot", "two feet", "1.5 ft"
    INCHES = "inches"  # "about 8 inches", 8"
    MEASURED = "measured"  # Peter's own observation


# Half the width of each rounding range, in inches. "A foot" means roughly 9
# to 15 in, "about 8 inches" roughly 6 to 10; a depth Peter measured is good
# to about an inch. A miss no bigger than this counts as a hit.
REPORT_ROUNDING: dict[Rounding, float] = {
    Rounding.WORDS_OR_FEET: 3.0,
    Rounding.INCHES: 2.0,
    Rounding.MEASURED: 1.0,
}

# The characters reported_depth.py strips from a numeric amount's unit before
# asking whether it means inches.
UNIT_STRIP = " -."

# A report may echo a station

# The station a report source may be copying, by mountain (the Forest
# Service's page points readers to June Lake, Q-0020). A mountain not listed
# gets no echo check.
ECHO_STATIONS: dict[str, str] = {"mt-st-helens": "jl"}
# A source is flagged when more than this share of its reports sit within
# rounding of that station's reading on the report's date, once it has at
# least ECHO_MIN_REPORTS reports with a reading that day. A warning only;
# its pairs are kept (Peter, 2026-12-16).
ECHO_SHARE = 0.75
ECHO_MIN_REPORTS = 5

# Stations glitch

# A daily reading more than this many inches above both neighbors (or below
# both) is a sensor spike, dropped as a glitch. A real storm adds snow that
# stays; a spike comes back within a day.
STATION_SPIKE_IN = 12.0

# Seasons

# Depth bands of the actual, in inches: lower bound included, upper not.
DEPTH_BANDS: tuple[tuple[float, float, str], ...] = (
    (0.0, 6.0, "0 to 6 in"),
    (6.0, 24.0, "6 to 24 in"),
    (24.0, 60.0, "24 to 60 in"),
    (60.0, float("inf"), "60 in and up"),
)
# The months whose refreshes count as winter toward a projection retune.
WINTER_MONTHS = frozenset({11, 12, 1, 2, 3, 4})

# When a retune is allowed (plan 10)

RETUNE_PROJECTION_MIN_DAYS = 30
RETUNE_PROJECTION_MIN_PAIRS = 100
RETUNE_PROJECTION_LEADS = (1, 2, 3)
RETUNE_FORMULA_MIN_PAIRS = 15
RETUNE_FORMULA_MIN_BANDS = 2
RETUNE_CARRY_FORWARD_MIN_PAIRS = 8

# The typical miss is the mean absolute miss, the measure the formulas'
# typical errors use (the config's "Leave-one-out mean absolute error"), so
# the two can be read side by side. The bias is the mean of ours minus actual.
# Numbers in the scorecard are rounded to this many decimals.
STAT_DECIMALS = 2

# Peter's observations score as a source of their own, beside ReportSource's.
OBSERVATION_SOURCE = "observation"
# An observation's time of day, Pacific, on a 24 hour clock.
OBSERVATION_TIME_FORMAT = "%H:%M"


class Question(StrEnum):
    """What is scored, each against its own actual (plan 10's table)."""

    FORMULA = "formula"  # the formula against a reported depth that day
    CARRY_FORWARD = "carry_forward"  # a report carried forward against the next report
    PROJECTION_STATIONS = "projection_stations"  # a station's projection against its reading
    PROJECTION_SNO_PARKS = "projection_sno_parks"  # a sno-park's projection against a report
    PROJECTION_MODELS = "projection_models"  # one day of model snow through the rule


class Grouping(StrEnum):
    SNO_PARK = "sno_park"
    STATION = "station"
    METHOD = "method"
    WAY = "way"
    SOURCE = "source"
    LIMITS = "limits"
    LEAD_DAY = "lead_day"
    MODEL = "model"
    MONTH = "month"
    DEPTH_BAND = "depth_band"


# The groupings each question is split by, in the scorecard's order. Month and
# depth band come from the actual's date and depth.
QUESTION_GROUPINGS: dict[Question, tuple[Grouping, ...]] = {
    Question.FORMULA: (Grouping.SNO_PARK, Grouping.METHOD, Grouping.SOURCE),
    Question.CARRY_FORWARD: (Grouping.SNO_PARK, Grouping.LIMITS, Grouping.METHOD, Grouping.SOURCE),
    Question.PROJECTION_STATIONS: (Grouping.STATION, Grouping.LEAD_DAY),
    Question.PROJECTION_SNO_PARKS: (
        Grouping.SNO_PARK,
        Grouping.WAY,
        Grouping.METHOD,
        Grouping.LEAD_DAY,
        Grouping.SOURCE,
    ),
    Question.PROJECTION_MODELS: (
        Grouping.MODEL,
        Grouping.SNO_PARK,
        Grouping.METHOD,
        Grouping.LEAD_DAY,
    ),
}
# Questions whose actual is a reported depth, so a miss within rounding is a hit.
REPORT_QUESTIONS = frozenset(
    {Question.FORMULA, Question.CARRY_FORWARD, Question.PROJECTION_SNO_PARKS}
)
# Questions few enough to list every pair in the scorecard.
LISTED_QUESTIONS = (Question.FORMULA, Question.CARRY_FORWARD)


class Limits(StrEnum):
    """Whether a carried forward pair sat inside the rule's age and change limits."""

    INSIDE = "inside"
    OUTSIDE = "outside"


class LeftOut(StrEnum):
    """Why a pair is shown but left out of the numbers a retune would fit."""

    GLITCH = "glitch"
    TIMING_UNSURE = "timing_unsure"


class Gap(StrEnum):
    """Why a pair could not be made although its actual date has passed."""

    NO_READING = "no_reading"
    NO_FORMULA = "no_formula"
    NO_TEMPERATURE = "no_temperature"


class ObservationField(StrEnum):
    OBSERVATIONS = "observations"
    DATE = "date"
    PLACE = "place"
    SNOW_DEPTH_IN = "snow_depth_in"
    TIME = "time"


class CardField(StrEnum):
    """state/scorecard.json's field names."""

    GENERATED_UTC = "generated_utc"
    QUESTIONS = "questions"
    ALL = "all"
    BY = "by"
    PAIRS = "pairs"
    LEFT_OUT = "left_out"
    BIAS_IN = "bias_in"
    TYPICAL_MISS_IN = "typical_miss_in"
    WORST_MISS = "worst_miss"
    MISS_IN = "miss_in"
    DATE = "date"
    REFRESH_UTC = "refresh_utc"
    HIT_SHARE = "hit_share"
    GAPS = "gaps"
    NOT_THIS_SEASON = "not_this_season"
    LISTED = "listed"
    FROM_DATE = "from_date"
    OURS_IN = "ours_in"
    ACTUAL_IN = "actual_in"
    ROUNDING_IN = "rounding_in"
    HIT = "hit"
    ECHO = "echo"
    STATION = "station"
    SOURCE = "source"
    REPORTS = "reports"
    WITHIN_ROUNDING = "within_rounding"
    SHARE = "share"
    FLAGGED = "flagged"
    MISSING_REFRESHES = "missing_refreshes"
    RETUNE = "retune"
    NEEDED = "needed"
    HAVE = "have"
    MET = "met"
    WINTER_DAYS = "winter_days"
    USABLE_PAIRS = "usable_pairs"
    DEPTH_BANDS = "depth_bands"
    LEAD_DAY = "lead_day"
    PROJECTION = "projection"
    FORMULA = "formula"
    CARRY_FORWARD = "carry_forward"
