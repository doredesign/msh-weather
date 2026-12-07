"""Puts the pipeline's package on sys.path, so the setup script reads the config's names from their one home.

The scripts run as `python3 -I`, which leaves both the scripts folder and the
pipeline's src folder off the path. The pipeline modules the setup script
imports (mountain_fields, mountain, satellite_settings, json_shape) use only
the standard library, so they load outside the pipeline's environment.
"""

import sys
from pathlib import Path

PIPELINE_SRC = Path(__file__).resolve().parent.parent / "pipeline" / "src"

if str(PIPELINE_SRC) not in sys.path:
    sys.path.insert(0, str(PIPELINE_SRC))
