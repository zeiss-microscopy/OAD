"""Find a surface with DefiniteFocus, optionally storing and recalling focus.

Edit the settings below before running this script. DefiniteFocus hardware is
required; this functionality is not inherently CD7-only. For CD7 immersion
workflows use a calibrated CD7 profile and Cd7FocusTracker instead. Hardware
validation of these additions is pending.
"""

# ruff: noqa: E402 -- imports follow the direct-script path bootstrap.
# Allow running this file directly from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio

from zen_api.lm.acquisition.v1 import DefiniteFocusServiceStub
from zen_api.lm.hardware.v1 import FocusServiceStub
from zen_api_utils.definite_focus import find_surface, recall_focus
from zen_api_utils.focus import move_focus_to_new_z_position
from zen_api_utils.misc import RpcTimeoutPolicy, open_zen_channel
from zen_api_utils.validation import AxisRange, boolean, finite

from python_examples.shared.paths import CONFIG_DIR

CONFIG_FILE = CONFIG_DIR / "config.ini"

# Supply a known starting Z and a permitted search/result window in meters.
# Choose these for the actual objective and carrier. None leaves them unset;
# the script checks them before opening a connection or moving hardware.
START_Z_M: float | None = None
Z_BOUNDS_M: tuple[float, float] | None = None

# True demonstrates storing the successful focus and then recalling it.
# DefiniteFocus stores an offset to its reference, not an absolute Z position.
STORE_AND_RECALL = False
DEMO_DISPLACEMENT_M: float | None = None  # Optional validated move before recall.


async def run_example(
    config_file, *, start_z_m, bounds, store_and_recall=False, demo_displacement_m=None
):
    """One generic DF find/store/displace/recall recipe; all lengths are meters."""
    if start_z_m is None or bounds is None:
        raise ValueError("Set START_Z_M and Z_BOUNDS_M for your objective and carrier")
    bounds.require(start_z_m, "start Z")
    boolean(store_and_recall, "store_and_recall")
    if demo_displacement_m is not None:
        finite(demo_displacement_m, "demo_displacement_m")
        if not store_and_recall:
            raise ValueError("A demonstration displacement requires store_and_recall")
    async with open_zen_channel(config_file, timeout_policy=RpcTimeoutPolicy()) as (
        channel,
        metadata,
    ):
        df_service = DefiniteFocusServiceStub(channel=channel, metadata=metadata)
        focus_service = FocusServiceStub(channel=channel, metadata=metadata)
        result = await find_surface(
            df_service,
            focus_service,
            start_z_m=start_z_m,
            bounds=bounds,
            store=store_and_recall,
        )
        print(f"Surface Z (m): {result.z_m}; attempts: {result.attempts}")
        recalled = None
        if store_and_recall:
            if demo_displacement_m is not None:
                target = bounds.require(result.z_m + demo_displacement_m, "demo Z")
                await move_focus_to_new_z_position(focus_service, target, limits=bounds)
            recalled = await recall_focus(df_service, focus_service, bounds=bounds)
            print(f"Recalled Z (m): {recalled.z_m}; attempts: {recalled.attempts}")
        return result, recalled


async def main() -> None:
    bounds = AxisRange(*Z_BOUNDS_M) if Z_BOUNDS_M is not None else None
    await run_example(
        CONFIG_FILE,
        start_z_m=START_Z_M,
        bounds=bounds,
        store_and_recall=STORE_AND_RECALL,
        demo_displacement_m=DEMO_DISPLACEMENT_M,
    )


if __name__ == "__main__":
    asyncio.run(main())
