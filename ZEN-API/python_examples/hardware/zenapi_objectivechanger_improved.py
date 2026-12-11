#################################################################
# File        : zenapi_objectivechanger_improved.py
# Institution : Carl Zeiss Microscopy GmbH
#
#
# Copyright(c) 2025 Carl Zeiss AG, Germany. All Rights Reserved.
#
# Permission is granted to use, modify and distribute this code,
# as long as this copyright notice remains part of the code.
#################################################################

"""H03: inventory validation and verified objective/optovar changes; not CD7-only.

Select slots and settling time for the actual microscope before running.
Changing optics needs a suitable sample clearance and invalidates stored focus.
"""

# ruff: noqa: E402 -- imports follow the direct-script path bootstrap.
# Allow running this file directly from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio

from zen_api.lm.hardware.v2 import (
    ObjectiveChangerServiceGetObjectivesRequest,
    ObjectiveChangerServiceStub,
    OptovarServiceGetOptovarsRequest,
    OptovarServiceStub,
)
from zen_api_utils.changers import set_optics_verified
from zen_api_utils.misc import RpcTimeoutPolicy, open_zen_channel
from zen_api_utils.objective import (
    get_current_objective_and_optovar,
    get_current_objective_and_optovar_names,
    require_objective,
    require_optovar,
)
from zen_api_utils.validation import finite, positive

from python_examples.shared.paths import CONFIG_DIR

CONFIG_FILE = CONFIG_DIR / "config.ini"
OBJECTIVE_SLOT: int | None = None  # No universal slot map.
OPTOVAR_SLOT: int | None = None
SETTLE_S: float | None = None  # Measure for this instrument.
TIMEOUT_S = 60.0
RETURN_TO_START = True


async def main() -> None:
    if OBJECTIVE_SLOT is None or OPTOVAR_SLOT is None or SETTLE_S is None:
        raise ValueError("Set OBJECTIVE_SLOT, OPTOVAR_SLOT and calibrated SETTLE_S")
    finite(SETTLE_S, "SETTLE_S", minimum=0)
    positive(TIMEOUT_S, "TIMEOUT_S")
    if SETTLE_S >= TIMEOUT_S:
        raise ValueError("SETTLE_S must fit TIMEOUT_S")
    async with open_zen_channel(CONFIG_FILE, timeout_policy=RpcTimeoutPolicy()) as (
        channel,
        metadata,
    ):
        objective = ObjectiveChangerServiceStub(channel=channel, metadata=metadata)
        optovar = OptovarServiceStub(channel=channel, metadata=metadata)
        objectives = await objective.get_objectives(
            ObjectiveChangerServiceGetObjectivesRequest()
        )
        optovars = await optovar.get_optovars(OptovarServiceGetOptovarsRequest())
        print("Objectives:", objectives)
        print("Optovars:", optovars)
        initial_obj, initial_opt = await get_current_objective_and_optovar(
            objective, optovar
        )
        # Validate every requested/return slot before any move.
        for slot in (initial_obj, OBJECTIVE_SLOT):
            require_objective(objectives, slot)
        for slot in (initial_opt, OPTOVAR_SLOT):
            require_optovar(optovars, slot)
        # Demonstrate each changer while preserving the other member of the pair.
        route = [(OBJECTIVE_SLOT, initial_opt)]
        if RETURN_TO_START:
            route.append((initial_obj, initial_opt))
        route.append((route[-1][0], OPTOVAR_SLOT))
        if RETURN_TO_START:
            route.append((initial_obj, initial_opt))
        for obj_slot, opt_slot in route:
            await set_optics_verified(
                objective,
                optovar,
                obj_slot,
                opt_slot,
                timeout_s=TIMEOUT_S,
                settle_s=SETTLE_S,
            )
            print(
                "Verified optics:",
                await get_current_objective_and_optovar_names(objective, optovar),
            )
        # On a failure the current state must be inspected; no forced return.


if __name__ == "__main__":
    asyncio.run(main())
