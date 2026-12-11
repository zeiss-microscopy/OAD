"""General software autofocus; requires a suitable SWAF experiment and service."""

# Adapted from SmartMic, Copyright (c) 2026 ETH Zurich (ScopeM), MIT License.
# Based on ZEISS examples, Copyright(c) 2025 Carl Zeiss AG, Germany.
# Permission is granted to use, modify and distribute this code,
# as long as this copyright notice remains part of the code.
from typing import Literal

from .compatibility import api_capabilities
from .definite_focus import FocusResult, _search
from .validation import AxisRange, finite, integer, positive


async def run_software_autofocus(
    service,
    experiment_id: str,
    *,
    timeout_s: float = 30,
    rpc_timeout_s: float | None = None,
    max_attempts: int = 1,
    retryable=None,
    result_unit: Literal["m", "um"] = "m",
    unit_provenance: str | None = None,
    bounds: AxisRange | None = None,
) -> FocusResult:
    """Run SWAF and return meters using the current generated meter contract.

    A legacy micrometer override requires explicit provenance. Hardware unit
    validation is still required for each actual instrument/gateway combination.
    The server search timeout and optional client RPC deadline are independent.
    Only caller-classified search failures may be retried.
    """
    if not isinstance(experiment_id, str) or not experiment_id.strip():
        raise ValueError("An explicit SWAF experiment_id is required")

    positive(timeout_s, "timeout_s")
    integer(max_attempts, "max_attempts", minimum=1)

    if rpc_timeout_s is not None:
        positive(rpc_timeout_s, "rpc_timeout_s")

    if result_unit not in ("m", "um") or result_unit == "um" and not unit_provenance:
        raise ValueError("Legacy SWAF units require explicit unit_provenance")

    with api_capabilities("Software autofocus", service, methods=("find_auto_focus",)):
        from zen_api.lm.acquisition.v1 import (
            ExperimentSwAutofocusServiceFindAutoFocusRequest,
        )

        request = ExperimentSwAutofocusServiceFindAutoFocusRequest(
            experiment_id=experiment_id, timeout=timeout_s
        )
        options = {} if rpc_timeout_s is None else {"timeout": rpc_timeout_s}
        response, attempts = await _search(
            lambda: service.find_auto_focus(request, **options),
            method="SWAF",
            max_attempts=max_attempts,
            retryable=retryable,
        )
    z_m = finite(response.focus_position, "SWAF position") * (
        1e-6 if result_unit == "um" else 1
    )
    if bounds is not None:
        bounds.require(z_m, "SWAF z_m")
    return FocusResult(z_m, attempts)


async def run_software_autofocus_from_path(
    experiment_service, swaf_service, server_path, **kwargs
) -> FocusResult:
    """Load a SWAF experiment on the ZEN host, then call the shared search helper."""
    from .experiment import load_experiment_from_path

    experiment_id = await load_experiment_from_path(experiment_service, server_path)
    return await run_software_autofocus(swaf_service, experiment_id, **kwargs)
