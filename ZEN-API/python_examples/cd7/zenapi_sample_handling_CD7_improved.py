#################################################################
# File        : zenapi_sample_handling_CD7_improved.py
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

"""H07: CD7-only LiveScan configuration and guarded tray load/eject.

The default is read-only. Explicit configuration edits use supported RPCs,
not XML mutation. Loading/ejecting requires a calibrated CD7 profile. LiveScan
controls sample handling; it does not mean live image streaming.
"""

# ruff: noqa: E402 -- imports follow the direct-script path bootstrap.
# Allow running this file directly from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio
from dataclasses import asdict, replace

from zen_api.acquisition.v1beta import ExperimentServiceStub
from zen_api.hardware.v1 import SimpleStageServiceStub
from zen_api.lm.hardware.v1 import FocusServiceStub, SampleCarrierServiceStub
from zen_api.lm.hardware.v2 import ObjectiveChangerServiceStub, OptovarServiceStub
from zen_api.lm.live_scan.v1 import (
    LiveScanServiceConfiguration,
    LiveScanServiceSetConfigurationRequest,
    LiveScanServiceStub,
)
from zen_api_utils.cd7.live_scan import (
    LiveScanConfiguration,
    format_live_scan_configuration,
    get_live_scan_configuration,
)
from zen_api_utils.cd7.procedures import eject_tray, load_tray_and_prescan
from zen_api_utils.cd7.session import Cd7Session
from zen_api_utils.misc import RpcTimeoutPolicy, open_zen_channel
from zen_api_utils.preflight import preflight
from zen_api_utils.validation import boolean, positive

from python_examples.cd7.zenapi_cd7_utils import load_profile
from python_examples.shared.paths import CONFIG_DIR

CONFIG_FILE = CONFIG_DIR / "my_config.ini"
# Empty means no persistent change. Example after calibration:
# CONFIGURATION_CHANGES = {"sample_holder_template": "YourCarrier.czsht", "read_barcodes": True}
# Do not copy illustrative refractive indices or disable bottom measurements blindly.
CONFIGURATION_CHANGES: dict[str, str | bool | float] = {}
LOAD_TRAY = False
EJECT_TRAY = False
PROFILE_FILE: Path | None = None
EXPECTED_CARRIER: str | None = (
    None  # Required for loading; must match the real carrier.
)
EXPECTED_MATERIAL: str | None = None
PAUSE_AFTER_LOAD_S = 2.0


def updated_configuration(
    current: LiveScanConfiguration, changes: dict
) -> LiveScanConfiguration:
    """Keep the original snapshot immutable; reject unknown/mistyped edits."""
    updated = replace(
        current, **changes
    )  # Unknown field names raise before SetConfiguration.
    for name, value in asdict(updated).items():
        if name == "refractive_index":
            positive(value, name)
        elif name in ("sample_holder_template", "material"):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a nonempty string")
        else:
            boolean(value, name)
    return updated


async def apply_configuration(experiment, live_scan) -> None:
    current = await get_live_scan_configuration(live_scan)
    print(format_live_scan_configuration(current))
    if CONFIGURATION_CHANGES:
        updated = updated_configuration(current, CONFIGURATION_CHANGES)
        await preflight(
            experiment
        )  # A busy microscope must not have its load configuration changed here.
        await live_scan.set_configuration(
            LiveScanServiceSetConfigurationRequest(
                config=LiveScanServiceConfiguration(**asdict(updated))
            )
        )
        print(
            "Updated:",
            format_live_scan_configuration(
                await get_live_scan_configuration(live_scan)
            ),
        )


async def main() -> None:
    if (LOAD_TRAY or EJECT_TRAY) and PROFILE_FILE is None:
        raise ValueError("Tray operations require a calibrated PROFILE_FILE")
    if LOAD_TRAY and not EXPECTED_CARRIER:
        raise ValueError("Set EXPECTED_CARRIER before loading a tray")
    from zen_api_utils.validation import finite

    finite(PAUSE_AFTER_LOAD_S, "PAUSE_AFTER_LOAD_S", minimum=0)
    profile = load_profile(str(PROFILE_FILE)) if LOAD_TRAY or EJECT_TRAY else None
    async with open_zen_channel(CONFIG_FILE, timeout_policy=RpcTimeoutPolicy()) as (
        channel,
        metadata,
    ):
        experiment = ExperimentServiceStub(channel=channel, metadata=metadata)
        live_scan = LiveScanServiceStub(channel=channel, metadata=metadata)
        await apply_configuration(experiment, live_scan)
        if not (LOAD_TRAY or EJECT_TRAY):
            return
        session = Cd7Session(
            profile=profile,
            experiment=experiment,
            stage=SimpleStageServiceStub(channel=channel, metadata=metadata),
            focus=FocusServiceStub(channel=channel, metadata=metadata),
            objective=ObjectiveChangerServiceStub(channel=channel, metadata=metadata),
            optovar=OptovarServiceStub(channel=channel, metadata=metadata),
            carrier=SampleCarrierServiceStub(channel=channel, metadata=metadata),
            live_scan=live_scan,
        )
        if LOAD_TRAY:
            # Verifies the carrier/bottom and returns notifications plus post-load state.
            # This does not restore the optics that were selected before loading.
            print(
                await load_tray_and_prescan(
                    session,
                    expected_carrier=EXPECTED_CARRIER,
                    expected_material=EXPECTED_MATERIAL,
                    require_df_bottom=True,
                )
            )
            await asyncio.sleep(PAUSE_AFTER_LOAD_S)
        if EJECT_TRAY:
            # ZEN handles tray retraction; do not add an independent Z=0 move.
            print(await eject_tray(session))


if __name__ == "__main__":
    asyncio.run(main())
