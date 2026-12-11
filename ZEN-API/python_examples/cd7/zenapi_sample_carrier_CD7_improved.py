#################################################################
# File        : zenapi_sample_carrier_CD7_improved.py
# Institution : Carl Zeiss Microscopy GmbH
#
#
# Remark: This works right now only for CellDiscoverer 7 !!!
#
# Copyright(c) 2025 Carl Zeiss AG, Germany. All Rights Reserved.
#
# Permission is granted to use, modify and distribute this code,
# as long as this copyright notice remains part of the code.
#################################################################

"""H06: CD7-only live carrier reads and optional guarded well travel.

GetInfo/GetCurrentContainer/MoveToContainer require CD7 hardware. WellPlate
itself is general indexing. By default this example only reads the live state.
For movement, copy cd7_profile.template.json and supply measured calibration.
"""

# ruff: noqa: E402 -- imports follow the direct-script path bootstrap.
# Allow running this file directly from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio

from zen_api.acquisition.v1beta import ExperimentServiceStub
from zen_api.hardware.v1 import SimpleStageServiceStub
from zen_api.lm.hardware.v1 import FocusServiceStub, SampleCarrierServiceStub
from zen_api.lm.hardware.v2 import ObjectiveChangerServiceStub, OptovarServiceStub
from zen_api.lm.live_scan.v1 import LiveScanServiceStub
from zen_api_utils.cd7.motion import move_to_container
from zen_api_utils.cd7.sample_carrier import (
    get_current_container,
    get_sample_carrier_info,
)
from zen_api_utils.cd7.session import Cd7Session
from zen_api_utils.misc import RpcTimeoutPolicy, open_zen_channel
from zen_api_utils.sample_carrier import WellPlate
from zen_api_utils.validation import finite

from python_examples.cd7.zenapi_cd7_utils import (
    load_profile,  # Reuse the JSON-to-profile example helper.
)
from python_examples.shared.paths import CONFIG_DIR

CONFIG_FILE = CONFIG_DIR / "my_config.ini"
MOVE_TO_WELLS = False
PROFILE_FILE: Path | None = (
    None  # A calibrated JSON file; the null template cannot move hardware.
)
WELL_INDICES = [(0, 0), (0, 11), (7, 11), (7, 0), (3, 5)]  # Zero-based API indices.
WELL_LABELS = ["A2", "A7", "H11", "H9", "D6"]
PAUSE_S = 1.0


def well_route(plate: WellPlate) -> list[tuple[int, int]]:
    """Validate both demonstrations completely before any travel."""
    route = list(WELL_INDICES)
    for row, column in route:
        plate.index_to_well(
            row, column
        )  # Reject coordinates outside this actual plate.
    return route + [plate.well_to_index(label) for label in WELL_LABELS]


async def main() -> None:
    if MOVE_TO_WELLS and PROFILE_FILE is None:
        raise ValueError(
            "Moving wells requires PROFILE_FILE with instrument calibration"
        )
    profile = load_profile(str(PROFILE_FILE)) if MOVE_TO_WELLS else None
    finite(PAUSE_S, "PAUSE_S", minimum=0)
    async with open_zen_channel(CONFIG_FILE, timeout_policy=RpcTimeoutPolicy()) as (
        channel,
        metadata,
    ):
        carrier = SampleCarrierServiceStub(channel=channel, metadata=metadata)
        # Without verified units, raw thickness/skirt fields remain raw values.
        info = await get_sample_carrier_info(
            carrier, **({"units": profile.carrier_units} if profile else {})
        )
        print("Live CD7 carrier:", info)
        plate = WellPlate(info.rows, info.columns)
        current = await get_current_container(carrier)
        print(
            "Current well:",
            (
                "unknown (not an error)"
                if current is None
                else plate.index_to_well(*current)
            ),
        )
        if not MOVE_TO_WELLS:
            return
        route = well_route(plate)
        session = Cd7Session(
            profile=profile,
            experiment=ExperimentServiceStub(channel=channel, metadata=metadata),
            stage=SimpleStageServiceStub(channel=channel, metadata=metadata),
            focus=FocusServiceStub(channel=channel, metadata=metadata),
            objective=ObjectiveChangerServiceStub(channel=channel, metadata=metadata),
            optovar=OptovarServiceStub(channel=channel, metadata=metadata),
            carrier=carrier,
            live_scan=LiveScanServiceStub(channel=channel, metadata=metadata),
        )
        for row, column in route:
            print("Moving to:", plate.index_to_well(row, column))
            # This guarded helper checks idle, refuses immersion and retracts Z.
            # The raw cd7.sample_carrier.move_to_container has no such motion policy.
            await move_to_container(session, row, column)
            await asyncio.sleep(PAUSE_S)
        # Travel leaves Z retracted; this example does not refocus or restore it.


if __name__ == "__main__":
    asyncio.run(main())
