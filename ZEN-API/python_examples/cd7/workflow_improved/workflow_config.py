#################################################################
# Copyright(c) 2025 Carl Zeiss AG, Germany. All Rights Reserved.
#
# Permission is granted to use, modify and distribute this code,
# as long as this copyright notice remains part of the code.
#################################################################

"""C01: CD7 calibration and workflow settings; edit these before running.

This copied workflow uses dry travel and refocuses after each well/optics change.
The original workflow and analysis algorithms remain available beside it.
All coordinates/offsets are meters. Hardware validation is still required.
"""

# ruff: noqa: E402 -- imports follow the direct-script path bootstrap.
# Allow running this file directly from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from python_examples.shared.paths import CONFIG_DIR, OUTPUT_DIR

CONFIG_FILE = CONFIG_DIR / "my_config.ini"
PROFILE_FILE: Path | None = None  # Calibrated copy of cd7_profile.template.json.
EXPECTED_CARRIER: str | None = None
EXPECTED_MATERIAL: str | None = None
THICKNESS_RANGE_M: tuple[float, float] | None = None

# Confirm only after validating objective changes and dry retraction/refocus on
# this instrument. There is no automatic immersion-bridge-preserving travel.
DRY_TRAVEL_POLICY_CONFIRMED = False
EXPECTED_OPTOVAR_POSITION: int | None = (
    None  # Preserved throughout every verified optics change.
)
# Seeds are specific to carrier + objective + the fixed optovar above.
# Provide an entry for each objective used for focus; there are no guessed seeds.
SURFACE_SEEDS_M: dict[int, float] = {}
# Calibrated imaging offset from the detected surface when SWAF is not used at
# the final acquisition objective (including RUN_SWAF=False). Explicit 0 is allowed.
IMAGING_OFFSETS_M: dict[int, float] = {}

WELLS = ["A1", "A2", "A3", "B1", "B2", "C5", "D6", "H12"]
OPTIMIZE_WELL_ORDER = True
RUN_SWAF = False
SWAF_EXPERIMENT = "ZEN_API_CD7_Workflow"
ACQ_EXPERIMENT = "ZEN_API_CD7_Workflow"
CHANGE_TO_SWAF_OBJECTIVE = False
OBJECTIVE_POS_SWAF: int | None = None
CHANGE_TO_ACQ_OBJECTIVE = False
OBJECTIVE_POS_ACQ: int | None = None
SWAF_TIMEOUT_S = 15.0
SWAF_RPC_TIMEOUT_S = 25.0

# Supported Z-stack RPC editing also works when RUN_SWAF=False: use the new
# per-well DF surface plus the calibrated imaging offset, never a stale/retracted Z.
MODIFY_ZSTACK = True
ZSTACK_RANGE_M = 20e-6
ZSTACK_INTERVAL_M = 3e-6
SHOW_ZSTACK_INFO = False
MOVE_SETTLE_S = 0.5

USE_ZEN_OUTPUT_FOLDER_DIRECTLY = False
IMAGE_FOLDER = OUTPUT_DIR / "cd7_workflow_improved"
FILENAME_TIMESTAMP_FORMAT = (
    "%Y%m%d_%H%M%S"  # Two final fields for the unchanged analysis parser.
)
RUN_IMAGE_ANALYSIS = True
POLL_INTERVAL_S = 1.0
FILE_SETTLE_S = 3.0
FILE_READY_TIMEOUT_S = 120.0
ANALYSIS_DRAIN_TIMEOUT_S = 600.0
