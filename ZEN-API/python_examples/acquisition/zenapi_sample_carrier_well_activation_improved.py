#################################################################
# File        : zenapi_sample_carrier_well_activation_improved.py
# Institution : Carl Zeiss Microscopy GmbH
#
# Copyright(c) 2025 Carl Zeiss AG, Germany. All Rights Reserved.
#
# Permission is granted to use, modify and distribute this code,
# as long as this copyright notice remains part of the code.
#################################################################

"""A11: configure experiment wells without a live CD7 GetInfo dependency.

SampleCarrierService also contains experiment-level APIs. Those supported
activation methods are distinct from its CD7-only live carrier operations.
An exported template describes the experiment, not physical sample placement.
"""

# ruff: noqa: E402 -- imports follow the direct-script path bootstrap.
# Allow running this file directly from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio
from uuid import uuid4

from zen_api.acquisition.v1beta import (
    ExperimentServiceCloneRequest,
    ExperimentServiceExportRequest,
    ExperimentServiceStub,
)
from zen_api.lm.hardware.v1 import (
    SampleCarrierServiceActivateContainersRequest,
    SampleCarrierServiceDeactivateContainersRequest,
    SampleCarrierServiceGetConfiguredContainersRequest,
    SampleCarrierServiceStub,
)
from zen_api_utils.experiment import (
    get_configured_containernames,
    load_experiment,
    run_experiment,
    save_experiment,
    stop_experiment,
)
from zen_api_utils.extract_czexp_plan import carrier_template_from_xml, extract_plan_xml
from zen_api_utils.misc import RpcTimeoutPolicy, open_zen_channel
from zen_api_utils.preflight import preflight
from zen_api_utils.sample_carrier import WellPlate

from python_examples.shared.paths import CONFIG_DIR

CONFIG_FILE = CONFIG_DIR / "my_config.ini"
EXPERIMENT_NAME = "ZEN_API_Well_Activation2"
ACTIVATE_FIRST_N = 2  # Validate enough configured wells exist before deactivating any.
RUN_ACQUISITION = False
OPEN_IN_ZEN = False  # Optional TCP display; requires ZEN's TCP service.


async def configure_wells(experiment, carrier):
    """Return the edited clone; all supported edits stay on this same ID."""
    original_id = await load_experiment(experiment, EXPERIMENT_NAME)
    exported = await experiment.export(
        ExperimentServiceExportRequest(experiment_id=original_id)
    )
    plan = extract_plan_xml(exported.xml, EXPERIMENT_NAME)
    for block in plan["acquisition_blocks"]:
        print(
            f"Block {block['block_index']}: {block['well_count']} wells, {block['position_count']} positions"
        )
    template = carrier_template_from_xml(exported.xml)
    if template is not None:
        print("Experiment carrier template:", template)
        if template.rows is not None and template.columns is not None:
            print(
                "Template layout:",
                len(WellPlate(template.rows, template.columns)),
                "wells",
            )
        if template.is_part_of_insert:
            print(
                "This template describes a slide inside an insert, not the enclosing slot"
            )
    # A missing layout is fine: activation uses configured names, not plate indices.
    clone = await experiment.clone(
        ExperimentServiceCloneRequest(experiment_id=original_id)
    )
    names = await get_configured_containernames(carrier, clone.experiment_id)
    from zen_api_utils.validation import integer

    integer(ACTIVATE_FIRST_N, "ACTIVATE_FIRST_N", minimum=1)
    if len(names) < ACTIVATE_FIRST_N:
        raise ValueError(
            f"Need {ACTIVATE_FIRST_N} configured wells, found {len(names)}; no activation changed"
        )
    selected = names[:ACTIVATE_FIRST_N]
    await carrier.deactivate_containers(
        SampleCarrierServiceDeactivateContainersRequest(
            experiment_id=clone.experiment_id, container_names=names
        )
    )
    await carrier.activate_containers(
        SampleCarrierServiceActivateContainersRequest(
            experiment_id=clone.experiment_id, container_names=selected
        )
    )
    states = await carrier.get_configured_containers(
        SampleCarrierServiceGetConfiguredContainersRequest(
            experiment_id=clone.experiment_id
        )
    )
    for container in states.configured_containers:
        print(container.container_name, "active:", container.is_activated)
    if not await save_experiment(
        clone,
        experiment,
        expname=f"{EXPERIMENT_NAME}_improved_{uuid4().hex[:12]}",
        overwrite=False,
    ):
        raise RuntimeError(
            "Saving the activation clone failed; acquisition was not started"
        )
    return clone


async def main() -> None:
    output_path = None
    async with open_zen_channel(CONFIG_FILE, timeout_policy=RpcTimeoutPolicy()) as (
        channel,
        metadata,
    ):
        experiment = ExperimentServiceStub(channel=channel, metadata=metadata)
        carrier = SampleCarrierServiceStub(channel=channel, metadata=metadata)
        await preflight(
            experiment
        )  # Idle check only; no loaded/live sample carrier needed.
        clone = await configure_wells(experiment, carrier)
        if RUN_ACQUISITION:
            try:
                output_path = await run_experiment(
                    experiment,
                    clone.experiment_id,
                    output_name=f"zenapi_well_activation_{uuid4().hex[:12]}",
                )
            except BaseException:
                try:
                    # Stop only the explicitly owned clone; preserve the original error.
                    await asyncio.wait_for(
                        stop_experiment(experiment, clone.experiment_id, wait_s=5),
                        timeout=10,
                    )
                except Exception as cleanup_error:
                    print("Owned acquisition stop failed:", cleanup_error)
                raise
            print("Saved CZI:", output_path)
    if OPEN_IN_ZEN and output_path is not None:
        from zen_api_utils.zen_tcpip import ZenCommands

        from zen_api_utils import zen_tcpip_commands

        ZenCommands(zen_tcpip_commands.add_image(str(output_path))).execute()


if __name__ == "__main__":
    asyncio.run(main())
