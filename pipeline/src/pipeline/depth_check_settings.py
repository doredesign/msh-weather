"""Every setting of the check on station depths (plan 16): one home, imported everywhere.

The limits were set by replaying past seasons of raw hourly readings with
scripts/replay_depth_check.py. Change one only after running it again.
"""

import datetime as dt

# How far a depth may move from the station's last good one beyond what the
# water explains, up or down. Wide on purpose, so a real surprise counts: at
# 12 in, a real storm at Sheep Canyon (2025-01-04) was refused.
DEPTH_ALLOWANCE_IN = 24.0
# The most new snow an inch of water can make: 5% water, lighter than any pack
# measured at these stations.
SNOW_PER_WATER_IN = 20.0
# With nothing good for this long, the station starts again from what it sends
# now, unless all it has sent since is one number, as a broken sensor does.
BELIEVE_AFTER = dt.timedelta(days=3)

# The hourly readings the check is given, back from the refresh. Longer than
# the estimate looks back, so a bad spell is outnumbered by good readings.
CHECK_DAYS = 10
# The estimate uses a station's newest good depth from this many days back,
# counted from midnight, and counts the station as missing without one.
LATEST_DAYS = 2
# A depth outside this is no depth at all (update.py's rule since the artifact).
DEPTH_RANGE_IN = (0.0, 400.0)
