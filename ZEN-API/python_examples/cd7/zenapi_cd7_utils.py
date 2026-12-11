"""CD7 only: read LiveScan config, or run a guarded tray operation.

Read only: python python_examples/cd7/zenapi_cd7_utils.py
Guarded load: add --action load --profile calibrated-cd7.json --carrier 'Your carrier'
Guarded eject: add --action eject --profile calibrated-cd7.json

Copy python_examples/config/cd7_profile.template.json and replace its null fields with actual
instrument calibration before using a tray action. The template cannot
validate or initiate movement as supplied. Hardware validation of
these new helpers is pending. LiveScan is sample handling, not image streaming.
"""

# ruff: noqa: E402 -- imports follow the direct-script path bootstrap.
# Allow running this file directly from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import argparse
import asyncio
import json

from zen_api.acquisition.v1beta import ExperimentServiceStub
from zen_api.hardware.v1 import SimpleStageServiceStub
from zen_api.lm.hardware.v1 import FocusServiceStub, SampleCarrierServiceStub
from zen_api.lm.hardware.v2 import ObjectiveChangerServiceStub, OptovarServiceStub
from zen_api.lm.live_scan.v1 import LiveScanServiceStub
from zen_api_utils.cd7.live_scan import (
    format_live_scan_configuration,
    get_live_scan_configuration,
)
from zen_api_utils.cd7.procedures import eject_tray, load_tray_and_prescan
from zen_api_utils.cd7.profile import Cd7Profile
from zen_api_utils.cd7.sample_carrier import CarrierUnits, get_sample_carrier_info
from zen_api_utils.cd7.session import Cd7Session
from zen_api_utils.misc import RpcTimeoutPolicy, open_zen_channel
from zen_api_utils.validation import AxisRange, TravelLimits

from python_examples.shared.paths import CONFIG_DIR


def load_profile(path: str) -> Cd7Profile:
    values = json.loads(Path(path).read_text(encoding="utf-8"))
    values["limits"] = TravelLimits(
        **{axis: AxisRange(**limits) for axis, limits in values["limits"].items()}
    )
    values["surface_window"] = AxisRange(**values["surface_window"])
    values["carrier_units"] = CarrierUnits(**values["carrier_units"])
    values["immersion_slots"] = frozenset(values["immersion_slots"])
    return Cd7Profile(**values)


async def main(args) -> None:
    profile = load_profile(args.profile) if args.profile else None
    async with open_zen_channel(args.config, timeout_policy=RpcTimeoutPolicy()) as (
        channel,
        metadata,
    ):

        def service(stub):
            return stub(channel=channel, metadata=metadata)

        live = service(LiveScanServiceStub)
        if args.action == "config":
            print(
                format_live_scan_configuration(await get_live_scan_configuration(live))
            )
            print(
                "Live CD7 carrier:",
                await get_sample_carrier_info(service(SampleCarrierServiceStub)),
            )
            return
        session = Cd7Session(
            profile,
            service(ExperimentServiceStub),
            service(SimpleStageServiceStub),
            service(FocusServiceStub),
            service(ObjectiveChangerServiceStub),
            service(OptovarServiceStub),
            service(SampleCarrierServiceStub),
            live,
        )
        if args.action == "load":
            print(await load_tray_and_prescan(session, expected_carrier=args.carrier))
        else:
            print(await eject_tray(session))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=CONFIG_DIR / "config.ini")
    parser.add_argument(
        "--action", choices=["config", "load", "eject"], default="config"
    )
    parser.add_argument(
        "--profile",
        help="JSON with instrument-verified limits, slots, units and focus policy",
    )
    parser.add_argument("--carrier", help="Expected carrier for guarded load")
    args = parser.parse_args()
    if args.action != "config" and not args.profile:
        parser.error("Tray movement requires an explicit calibrated profile")
    if args.action == "load" and not args.carrier:
        parser.error("Load requires an expected carrier")
    asyncio.run(main(args))
