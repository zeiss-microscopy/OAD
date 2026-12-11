"""Read Z, optionally move focus, and optionally run software autofocus.

Edit the settings below and run the file from your Python environment or IDE.
With the default settings only the current Z position is read. Coordinates and
focus results are in meters. Instrument/gateway hardware validation is pending.
"""

# ruff: noqa: E402 -- imports follow the direct-script path bootstrap.
# Allow running this file directly from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio

from zen_api.acquisition.v1beta import ExperimentServiceStub
from zen_api.lm.acquisition.v1 import ExperimentSwAutofocusServiceStub
from zen_api.lm.hardware.v1 import FocusServiceStub
from zen_api_utils.autofocus import run_software_autofocus_from_path
from zen_api_utils.focus import get_current_z_position, move_focus_to_new_z_position
from zen_api_utils.misc import RpcTimeoutPolicy, open_zen_channel
from zen_api_utils.validation import AxisRange

from python_examples.shared.paths import CONFIG_DIR

# Edit these settings for your instrument.
CONFIG_FILE = CONFIG_DIR / "config.ini"

# None skips the operation. For example, TARGET_Z_M = 1000e-6 requests 1000 um.
TARGET_Z_M: float | None = None
# Supply a ZEN experiment configured for SWAF, e.g. r"C:\Experiments\swaf.czexp".
# ZEN resolves this path on its own computer, which may differ from this client.
SWAF_EXPERIMENT_PATH: str | None = None

# Before enabling movement or SWAF, supply your permitted (minimum, maximum) Z.
# Use bounds verified for the actual objective and carrier, not generic limits.
Z_BOUNDS_M: tuple[float, float] | None = None


async def main() -> None:
    bounds = AxisRange(*Z_BOUNDS_M) if Z_BOUNDS_M is not None else None
    if (TARGET_Z_M is not None or SWAF_EXPERIMENT_PATH is not None) and bounds is None:
        raise ValueError("Set Z_BOUNDS_M before enabling focus movement or SWAF")

    async with open_zen_channel(CONFIG_FILE, timeout_policy=RpcTimeoutPolicy()) as (
        channel,
        metadata,
    ):
        focus_service = FocusServiceStub(channel=channel, metadata=metadata)
        current_z_m = await get_current_z_position(focus_service)
        print(f"Current Z (m): {current_z_m}")

        if TARGET_Z_M is not None:
            # This helper checks the requested range, moves Z, then verifies
            # the actual position. It does not add a CD7 immersion policy.
            actual_z_m = await move_focus_to_new_z_position(
                focus_service, TARGET_Z_M, limits=bounds
            )
            print(f"Actual Z after movement (m): {actual_z_m}")

        if SWAF_EXPERIMENT_PATH is not None:
            experiment_service = ExperimentServiceStub(
                channel=channel, metadata=metadata
            )
            swaf_service = ExperimentSwAutofocusServiceStub(
                channel=channel, metadata=metadata
            )

            # Load the autofocus experiment and run its configured search.
            # timeout_s limits ZEN's search; rpc_timeout_s limits our wait.
            result = await run_software_autofocus_from_path(
                experiment_service,
                swaf_service,
                SWAF_EXPERIMENT_PATH,
                timeout_s=30,
                rpc_timeout_s=40,
                bounds=bounds,
            )
            print(f"SWAF Z (m): {result.z_m}; attempts: {result.attempts}")


if __name__ == "__main__":
    asyncio.run(main())
