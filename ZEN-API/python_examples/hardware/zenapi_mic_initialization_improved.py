"""A16: microscope initialization/calibration RPCs with managed connection.

This is general microscope functionality, not CD7-only. General acquisition
preflight does not check initialization or calibration and cannot replace it.
"""

# ruff: noqa: E402 -- imports follow the direct-script path bootstrap.
# Allow running this file directly from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio

from grpclib import GRPCError
from grpclib.const import Status
from zen_api_utils.compatibility import api_capabilities
from zen_api_utils.misc import RpcTimeoutPolicy, open_zen_channel
from zen_api_utils.validation import positive

from python_examples.shared.paths import CONFIG_DIR

CONFIG_FILE = CONFIG_DIR / "my_config.ini"
START_IF_UNINITIALIZED = (
    False  # Enable intentionally: initialization can move hardware.
)
READ_TIMEOUT_S = 60.0
INITIALIZATION_TIMEOUT_S: float | None = (
    None  # Choose from later hardware measurements.
)


def microscope_api():
    # Some generated versions lack MicroscopeService entirely. Import lazily so
    # this example can still be imported and reviewed on those versions.
    from zen_api.lm.hardware import v1 as api

    with api_capabilities(
        "Microscope initialization",
        api,
        members=(
            "MicroscopeServiceStub",
            "MicroscopeServiceGetStateRequest",
            "MicroscopeServiceStartInitializationRequest",
        ),
    ):
        return api


async def inspect_or_initialize(microscope, api=None) -> None:
    api = microscope_api() if api is None else api
    with api_capabilities(
        "Microscope initialization", microscope, methods=("get_state",)
    ):
        state = await microscope.get_state(api.MicroscopeServiceGetStateRequest())
    if not state.is_initialized:
        if not START_IF_UNINITIALIZED:
            print("Microscope is uninitialized; START_IF_UNINITIALIZED is disabled")
            return
        if INITIALIZATION_TIMEOUT_S is None:
            raise ValueError(
                "Set INITIALIZATION_TIMEOUT_S before starting initialization"
            )
        positive(INITIALIZATION_TIMEOUT_S, "INITIALIZATION_TIMEOUT_S")
        with api_capabilities(
            "Microscope initialization", microscope, methods=("start_initialization",)
        ):
            result = await microscope.start_initialization(
                api.MicroscopeServiceStartInitializationRequest(),
                timeout=INITIALIZATION_TIMEOUT_S,
            )
        print("Initialization request result:", result)
        # An accepted startup request is not proof of completed calibration.
        return
    print("Microscope is initialized")
    # The original example's calibration requests are absent from all three
    # checked-in generated versions (2026.5.1 / 7.1 / 11.1). Do not fabricate
    # their messages or infer calibration from initialization. Future generated
    # clients can expose these optional methods without changing this example.
    for name, method_name, request_name in (
        ("Focus", "get_focus_state", "MicroscopeServiceGetFocusStateRequest"),
        ("Stage", "get_stage_state", "MicroscopeServiceGetStageStateRequest"),
    ):
        method = getattr(microscope, method_name, None)
        request_type = getattr(api, request_name, None)
        if not callable(method) or request_type is None:
            print(f"{name} calibration state unavailable in this generated API")
            continue
        try:
            with api_capabilities(f"{name} calibration state"):
                calibration = await method(request_type())
        except GRPCError as error:
            if error.status != Status.FAILED_PRECONDITION:
                raise
            print(f"{name} calibration state unavailable on this microscope: {error}")
        else:
            print(f"{name} calibrated: {calibration.is_calibrated}")


async def main() -> None:
    api = microscope_api()  # Capability failure precedes connection.
    async with open_zen_channel(
        CONFIG_FILE, timeout_policy=RpcTimeoutPolicy(read_s=READ_TIMEOUT_S)
    ) as (channel, metadata):
        await inspect_or_initialize(
            api.MicroscopeServiceStub(channel=channel, metadata=metadata), api
        )


if __name__ == "__main__":
    asyncio.run(main())
