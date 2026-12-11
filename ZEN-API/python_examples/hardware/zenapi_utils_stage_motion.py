"""Set stage speed and acceleration from a Python script.

Edit the settings below, then run this file from your Python environment or
IDE. Values are percentages of the device maximum, from 0 to 100. Settings
remain in effect after the connection closes. Hardware validation is pending.
"""

# ruff: noqa: E402 -- imports follow the direct-script path bootstrap.
# Allow running this file directly from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio

from zen_api.hardware.v1 import SimpleStageServiceStub
from zen_api_utils.misc import RpcTimeoutPolicy, open_zen_channel
from zen_api_utils.stage import set_stage_motion

from python_examples.shared.paths import CONFIG_DIR

CONFIG_FILE = CONFIG_DIR / "config.ini"

# None leaves a setting unchanged. This example requests 40% acceleration
# while preserving the current speed; replace the values for your experiment.
SPEED_PERCENT: float | None = None
ACCELERATION_PERCENT: float | None = 40.0

# Some CD7 gateways accept acceleration but reject speed. False raises if any
# requested setting is unsatisfied. True explicitly accepts a partial result.
ALLOW_PARTIAL = False


async def main() -> None:
    async with open_zen_channel(CONFIG_FILE, timeout_policy=RpcTimeoutPolicy()) as (
        channel,
        metadata,
    ):
        stage_service = SimpleStageServiceStub(channel=channel, metadata=metadata)

        # Speed and acceleration are applied independently. A failed setting
        # does not undo another setting that the device already accepted.
        result = await set_stage_motion(
            stage_service,
            speed_percent=SPEED_PERCENT,
            acceleration_percent=ACCELERATION_PERCENT,
            allow_partial=ALLOW_PARTIAL,
        )

        # Each result contains the requested value, X/Y readbacks and any error.
        # None means that setting was not requested.
        print("Speed:", result.speed)
        print("Acceleration:", result.acceleration)


if __name__ == "__main__":
    asyncio.run(main())
