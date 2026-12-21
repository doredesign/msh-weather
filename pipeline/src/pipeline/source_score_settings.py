"""Every setting for the source scores (plan 13, stage B): one home, imported everywhere.

The source scorecard measures how far each source, and the middle forecast,
was from what the SNOTEL stations measured, by lead day. It changes no number
the page shows. These are starting values, set from the stations' own hourly
readings of Oct 1 to Dec 20, 2026 where a comment says so.
"""

from enum import StrEnum

from pipeline.source_log_settings import MIDDLE, Source

# --- What is scored -----------------------------------------------------------

# The sources in the scorecard's order: the five the forecast combines, then
# the middle forecast as if it were one. A source an entry names beyond these
# is scored too, after them.
SCORED_SOURCES: tuple[str, ...] = (*Source, MIDDLE)
# A day item of a station covers lead days 1 (the day the refresh ran on,
# counted from the refresh's hour) to 7.
MAX_LEAD_DAY = 7

# --- The readings -------------------------------------------------------------

# NRCS AWDB runs an hour or two behind. A day is scored once it ended at least
# this many hours ago, so its last hour is not mistaken for a missing one.
READINGS_LAG_HOURS = 3
# One request covers at most this many days of hourly readings: 81 days for
# six stations took 16 s on 2026-12-20, against a 30 s fetch timeout.
READINGS_CHUNK_DAYS = 31

# --- Rules for messy readings ---------------------------------------------------

# A temperature spike: one hour more than this many degrees F above both of
# its neighbors, or below both. It is left out of the high and the low. The
# season's largest such step at the six stations was 6 F, so this takes out
# only a sensor fault.
TEMP_SPIKE_F = 10.0
# Too few hours: a window with less than this share of its hourly temperatures
# gives no high and no low.
TEMP_MIN_HOURS_SHARE = 0.75
# A missing hour or two is bridged (the high and low come from the rest); a
# run of more missing hours than this could hide either, and leaves the day
# out.
TEMP_MAX_GAP_HOURS = 2
# The day a refresh ran on counts from the refresh's hour. With fewer hours
# than this left in it, the day is not scored at that lead.
MIN_WINDOW_HOURS = 6
# The precipitation total steps in tenths of an inch and wobbles: it fell by
# 0.1 in from one hour to the next about once a day at every station, by 0.2
# in now and then, by 0.3 in four times in the season. A fall of more than
# this below the highest total so far in the window is a reset or a
# correction by NRCS, and leaves the day out. A smaller net fall over a day
# counts as no precipitation, never as a negative amount.
PREC_STEP_DOWN_IN = 0.3
# The water in the snow moving more than this many inches in an hour is a
# sensor fault (Surprise Lakes dropped 3.5 in and came back nine times in the
# season), and leaves the day out of rain or snow.
WATER_JUMP_IN = 1.0
# Readings are compared after rounding to this many decimals: they come in
# tenths, and binary fractions of tenths do not subtract cleanly.
READING_DECIMALS = 2

# --- Rain or snow ---------------------------------------------------------------

# Rain or snow is scored on station days with at least this much measured.
WET_DAY_MIN_IN = 0.3
# A source's share of snow means something only when it forecast this much,
# the floor forecast.py's precip_type uses.
SOURCE_WET_MIN_IN = 0.01
# forecast.py's precip_type thresholds on the share of precipitation falling
# as snow: this much or more is snow, RAIN_SHARE_MAX or less is rain, between
# them a mix.
SNOW_SHARE_MIN = 0.75
RAIN_SHARE_MAX = 0.25

# --- When stage D may start (plan 13) ---------------------------------------------

READY_MIN_DAYS = 30
READY_MIN_PAIRS = 100
READY_LEAD_DAYS = (1, 2, 3)
# The pairs counted toward the minimums are the middle forecast's: one for
# each station and refresh at a lead day, the same count plan 10 uses, and
# every refresh has one (HRRR stops at 48 hours).
READY_SOURCE = MIDDLE
READY_MIN_WET_DAYS = 15
READY_MIN_RAIN_DAYS = 1
READY_MIN_SNOW_DAYS = 1

# Numbers in the scorecard are rounded to this many decimals.
STAT_DECIMALS = 2


class Question(StrEnum):
    """What is scored, each against a measurement."""

    HIGH = "high"  # a day's high against the highest hourly temperature
    LOW = "low"  # a day's low against the lowest
    PRECIP = "precip"  # a day's precipitation against the rise of the station's total
    RAIN_OR_SNOW = "rain_or_snow"  # the share falling as snow against the measured share
    FREEZING_LEVEL = "freezing_level"  # the freezing level against the Salem balloon's


class Unit(StrEnum):
    DEGREES_F = "F"
    INCHES = "in"
    SHARE = "share"
    FEET = "ft"


QUESTION_UNITS: dict[Question, Unit] = {
    Question.HIGH: Unit.DEGREES_F,
    Question.LOW: Unit.DEGREES_F,
    Question.PRECIP: Unit.INCHES,
    Question.RAIN_OR_SNOW: Unit.SHARE,
    Question.FREEZING_LEVEL: Unit.FEET,
}


class Grouping(StrEnum):
    SOURCE = "source"
    STATION = "station"
    LEAD_DAY = "lead_day"
    MONTH = "month"


STATION_GROUPINGS = (Grouping.SOURCE, Grouping.STATION, Grouping.LEAD_DAY, Grouping.MONTH)
# The balloon is one place, so its question is not split by station.
QUESTION_GROUPINGS: dict[Question, tuple[Grouping, ...]] = {
    Question.HIGH: STATION_GROUPINGS,
    Question.LOW: STATION_GROUPINGS,
    Question.PRECIP: STATION_GROUPINGS,
    Question.RAIN_OR_SNOW: STATION_GROUPINGS,
    Question.FREEZING_LEVEL: (Grouping.SOURCE, Grouping.LEAD_DAY, Grouping.MONTH),
}
MONTH_FORMAT = "%Y-%m"


class LeftOut(StrEnum):
    """Why a pair has our number but no measurement to set it against."""

    SHORT_WINDOW = "short_window"  # too little of the refresh's own day was left
    TOO_FEW_HOURS = "too_few_hours"  # too few hourly temperatures for a high and a low
    LONG_GAP = "long_gap"  # a run of missing hours that could hide the high or the low
    MISSING_READING = "missing_reading"  # no total at the window's start or its end
    STEP_DOWN = "step_down"  # the precipitation total stepped down
    WATER_JUMP = "water_jump"  # the water in the snow jumped


class Gap(StrEnum):
    """Why a pair could not be made at all: our side is missing."""

    NO_PLACE = "no_place"  # the forecast did not cover the station that refresh
    NO_SOURCE = "no_source"  # the source did not cover the day (HRRR past 48 hours)
    NO_NUMBER = "no_number"  # the source covered the day without this number
    SOURCE_DRY = "source_dry"  # the source forecast no precipitation, so no share of snow


class PrecipType(StrEnum):
    """What was falling, in forecast.py's precip_type words."""

    SNOW = "snow"
    MIX = "mix"
    RAIN = "rain"
    NONE = "none"


# The field of an observation that says what was falling; the rest of an
# observation's fields are score_settings.ObservationField.
OBSERVATION_FALLING = "falling"


class CardField(StrEnum):
    """source_scorecard.json's field names."""

    GENERATED_UTC = "generated_utc"
    MOUNTAIN = "mountain"
    ENTRIES = "entries"
    FIRST_REFRESH_UTC = "first_refresh_utc"
    LAST_REFRESH_UTC = "last_refresh_utc"
    DAYS = "days"
    READINGS = "readings"
    FROM_UTC = "from_utc"
    TO_UTC = "to_utc"
    STATIONS = "stations"
    HOURS = "hours"
    TEMPERATURE = "temperature"
    PRECIP_TOTAL = "precip_total"
    WATER = "water"
    TEMPERATURE_SPIKES = "temperature_spikes"
    QUESTIONS = "questions"
    UNIT = "unit"
    ALL = "all"
    BY = "by"
    PAIRS = "pairs"
    STATION_DAYS = "station_days"
    LEFT_OUT = "left_out"
    BIAS = "bias"
    TYPICAL_MISS = "typical_miss"
    WORST_MISS = "worst_miss"
    MISS = "miss"
    DATE = "date"
    REFRESH_UTC = "refresh_utc"
    STATION = "station"
    SOURCE = "source"
    LEAD_DAY = "lead_day"
    GAPS = "gaps"
    NOT_DUE = "not_due"
    NOT_WET = "not_wet"
    FLIGHTS = "flights"
    ONE_CROSSING = "one_crossing"
    SEVERAL_CROSSINGS = "several_crossings"
    BELOW_FREEZING = "below_freezing"
    OBSERVATIONS = "observations"
    TIME = "time"
    PLACE = "place"
    FALLING = "falling"
    SAID = "said"
    SOURCES = "sources"
    READY = "ready"
    NEEDED = "needed"
    HAVE = "have"
    MET = "met"
    PRECIPITATION = "precipitation"
    RAIN_OR_SNOW = "rain_or_snow"
    WET_STATION_DAYS = "wet_station_days"
    MOSTLY_RAIN_DAYS = "mostly_rain_days"
    MOSTLY_SNOW_DAYS = "mostly_snow_days"
