"""Read stage, focus and objective information from a Python script.

Edit CONFIG_FILE below, then run this file in your Python environment or IDE.
The script reads hardware state without moving anything and does not require
CD7 or LiveScan. The corresponding ZEN services must be available.
"""

# ruff: noqa: E402 -- imports follow the direct-script path bootstrap.
# Allow running this file directly from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio

from zen_api.hardware.v1 import SimpleStageServiceStub
from zen_api.lm.hardware.v1 import FocusServiceStub
from zen_api.lm.hardware.v2 import ObjectiveChangerServiceStub
from zen_api_utils.focus import get_current_z_position
from zen_api_utils.misc import RpcTimeoutPolicy, open_zen_channel
from zen_api_utils.objective import get_active_objective
from zen_api_utils.stage import get_stageXY_position_simple

from python_examples.shared.paths import CONFIG_DIR

# Connection settings, including the gateway address and certificate, come
# from the config.ini next to this script. Change this path if needed.
CONFIG_FILE = CONFIG_DIR / "config.ini"


async def main() -> None:
    # All service clients share one connection. The context manager closes it
    # when this block finishes, including when a query raises an exception.
    async with open_zen_channel(CONFIG_FILE, timeout_policy=RpcTimeoutPolicy()) as (
        channel,
        metadata,
    ):
        stage_service = SimpleStageServiceStub(channel=channel, metadata=metadata)
        focus_service = FocusServiceStub(channel=channel, metadata=metadata)
        objective_service = ObjectiveChangerServiceStub(
            channel=channel, metadata=metadata
        )

        # Utility functions await the ZEN response and return Python objects.
        # Stage and focus coordinates are in meters.
        xy = await get_stageXY_position_simple(stage_service)
        z_m = await get_current_z_position(focus_service)
        objective = await get_active_objective(objective_service)

        print(f"Stage XY (m): {xy.x}, {xy.y}")
        print(f"Focus Z (m): {z_m}")
        print(f"Objective: {objective.name}, changer position {objective.position}")


if __name__ == "__main__":
    # Start the async ZEN client when this file is run, but not when imported.
    # From an async notebook or another async function, use: await main()
    asyncio.run(main())
