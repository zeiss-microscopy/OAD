"""General Z-drive helpers. Requires FocusService; all coordinates are meters."""

from .compatibility import api_capabilities
from .validation import AxisRange, finite


async def get_current_z_position(service) -> float:
    """Read finite Z in meters without motion; unsupported RPCs are diagnosed."""
    with api_capabilities("Focus position", service, methods=("get_position",)):
        from zen_api.lm.hardware.v1 import FocusServiceGetPositionRequest

        response = await service.get_position(FocusServiceGetPositionRequest())
    return finite(response.value, "focus readback_m")


async def move_focus_to_new_z_position(
    service,
    z_m: float,
    *,
    tolerance_m: float = 0.25e-6,
    limits: AxisRange | None = None,
    settle_s: float = 0,
    recoverable=None,
) -> float:
    """Move absolute Z and verify readback, returning actual meters.

    No implicit retraction, immersion policy, fallback or retry is applied.
    Instrument limits are explicit. ``recoverable`` may recognize a tested
    not-reached gRPC error; every other failure retains its identity.
    """
    from ._motion import verified_move

    finite(z_m, "z_m")
    if limits is not None:
        limits.require(z_m, "z_m")
    actual = None

    async def distance() -> float:
        nonlocal actual
        actual = await get_current_z_position(service)
        return abs(actual - z_m)

    with api_capabilities(
        "Focus movement", service, methods=("move_to", "get_position")
    ):
        from zen_api.lm.hardware.v1 import FocusServiceMoveToRequest

        await verified_move(
            lambda: service.move_to(FocusServiceMoveToRequest(value=z_m)),
            distance,
            tolerance_m=tolerance_m,
            settle_s=settle_s,
            recoverable=recoverable,
        )
    assert actual is not None
    return actual
