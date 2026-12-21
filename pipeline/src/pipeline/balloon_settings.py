"""Settings for the Salem weather balloon's freezing level (plan 13).

The National Weather Service flies a balloon from Salem, Oregon, twice a day
(00 and 12 UTC) and sends the heights at which it crossed freezing as a short
coded line, the RADAT, in the product type FZL on api.weather.gov:

    SLE 1200 RADAT 87160
    SLE 0000 RADAT 75L058069086
    SLE 1200 RADAT ZERO

The code, from Aviation Weather Services (AC 00-45E, FAA and National Weather
Service, December 1999, section 3, "Radiosonde Additional Data (RADATs)",
https://www.faa.gov/documentLibrary/media/Advisory_Circular/AC_00-45E.pdf):

    Stn ID Time RADAT UU (D) (hhh)(hhh)(hhh)(/n)

UU is the relative humidity at the freezing level in percent; with several
levels, the highest humidity at any of them. D is L, M or H (lowest, middle,
highest): which level had that humidity, left out when one level is coded.
Each hhh is a height in hundreds of feet above sea level. Up to three levels
are coded; when the balloon crossed freezing more than three times they are
the lowest, the highest and the one between with the highest humidity, and /n
is how many more there were. ZERO means the whole flight was below freezing.

The Federal Meteorological Handbook No. 3 (1997, 5.2.2.6) gives the same
choice of three levels. It also speaks of U.S. Standard Atmosphere heights
(what a pressure altimeter shows), which would differ from the true height by
a few hundred feet when the pressure is far from standard. Measured, not
assumed: on the 14 Salem flights of Dec 14 to 20, 2026, the coded heights sat
within about 250 ft of the true height of freezing worked out from each
flight's own sounding (the MAN and SGL products), and 350 to 450 ft above the
pressure altimeter's height on the days the two differed most. So a coded
height is read as feet above sea level, as the circular says.

Not defined in either: what UU 00 means (two digits cannot hold 100), and any
word for a flight with no data. The humidity is checked but not kept as a
number; a line the code above does not cover is refused.
"""

import re

BALLOON_STATION = "SLE"
BALLOON_PRODUCT_TYPE = "FZL"
# A flight every 12 hours and a refresh about every 12: each flight is seen by
# about four refreshes, so one that fails does not lose it.
BALLOON_LOOKBACK_HOURS = 48

PRODUCT_LIST_URL = "https://api.weather.gov/products/types/{type}/locations/{station}"
PRODUCT_URL = "https://api.weather.gov/products/{id}"

# The product's time of issue sits within minutes of the flight's nominal
# hour. A line whose hour is further from it than this is not that flight.
FLIGHT_MAX_HOURS_FROM_ISSUE = 6

FEET_PER_HEIGHT_UNIT = 100
HEIGHT_DIGITS = 3
MAX_CODED_LEVELS = 3
# The flight's hour and minute, UTC, as the line writes them.
FLIGHT_TIME_FORMAT = "%H%M"
BELOW_FREEZING = "ZERO"

# The line: station, time, the word RADAT, the group, and the telegram's "=".
RADAT_LINE = re.compile(
    r"^(?P<station>[A-Z]{3}) (?P<time>\d{4}) RADAT (?P<group>\S+?)=?$", re.MULTILINE
)
# The group when the balloon found a freezing level.
RADAT_LEVELS = re.compile(
    r"(?P<humidity>\d{2})(?P<which>[LMH])?(?P<heights>(?:\d{3}){1,3})(?:/(?P<more>\d))?"
)

# api.weather.gov's field names.
LIST_GRAPH = "@graph"
PRODUCT_ID = "id"
PRODUCT_ISSUED = "issuanceTime"
PRODUCT_TEXT = "productText"
