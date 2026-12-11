"""Read-only general ZEN acquisition checks; no CD7 or sample-carrier dependency.

No experiment needs to be loaded and no CZEXP sample-carrier definition is
required. ExperimentService.GetStatus without an ID queries active acquisition
state. This point-in-time observation cannot reserve the microscope against
another client or establish the physical state of the instrument.

Live SampleCarrierService.GetInfo/GetCurrentContainer/MoveToContainer are CD7
operations in the supplied API examples. They are intentionally absent here.
For CD7 carrier, LiveScan and immersion checks use cd7.procedures.preflight_cd7.
Experiment-level container configuration and offline carrier-template parsing
are distinct from reading the live CD7 carrier.
"""

from dataclasses import dataclass

from .experiment import is_microscope_busy


class PreflightFailed(RuntimeError):
    """A required run precondition is not met."""


@dataclass(frozen=True)
class PreflightResult:
    """Observed acquisition state, not proof that all hardware is stationary."""

    idle: bool


async def preflight(experiment_service) -> PreflightResult:
    """Require an idle ZEN acquisition service; no loaded experiment is required.

    This general check only needs ExperimentService.GetStatus. It does not
    query live sample-carrier hardware or inspect a saved experiment's XML.
    A busy acquisition raises PreflightFailed. Transport and compatibility
    errors propagate; they never count as an idle microscope. Physical motion
    unrelated to acquisition is not covered by the acquisition busy flags.
    """
    # No experiment ID: query globally active acquisition state.
    if await is_microscope_busy(experiment_service):
        raise PreflightFailed("An experiment/acquisition is active")
    return PreflightResult(idle=True)
