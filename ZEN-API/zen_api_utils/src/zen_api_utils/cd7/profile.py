"""Explicit calibration and behavior for one CD7; no universal slot/axis map."""

from dataclasses import dataclass
from pathlib import Path

from .sample_carrier import CarrierUnits
from ..validation import AxisRange, TravelLimits, finite, integer, positive


@dataclass(frozen=True)
class Cd7Profile:
    """Instrument policy populated from later hardware validation.

    Identifiers/provenance are supplied by the operator, not discovered proof.
    Axis limits are meters; timeouts seconds. A surface seed/window is specific
    to the objective and carrier and must be replaced when either changes.
    """

    instrument_id: str
    verified_software: str
    limits: TravelLimits
    carrier_units: CarrierUnits
    dry_objective_slot: int
    immersion_slots: frozenset[int]
    retract_z_m: float
    surface_window: AxisRange
    approach_offset_m: float
    optics_settle_s: float
    optics_timeout_s: float = 120
    eject_timeout_s: float = 120
    load_timeout_s: float = 600
    bottom_timeout_s: float = 60
    poll_s: float = 0.5
    motion_tolerance_m: float = 0.25e-6
    max_surface_change_m: float = 20e-6
    logging_dir: Path | None = None

    def __post_init__(self) -> None:
        if not self.instrument_id.strip() or not self.verified_software.strip():
            raise ValueError(
                "CD7 profile requires instrument and calibration software identities"
            )
        if self.carrier_units.thickness is None:
            raise ValueError("CD7 workflow requires verified carrier thickness units")
        integer(self.dry_objective_slot, "dry_objective_slot", minimum=1)
        slots = frozenset(self.immersion_slots)
        for slot in slots:
            integer(slot, "immersion slot", minimum=1)
        object.__setattr__(self, "immersion_slots", slots)
        if self.dry_objective_slot in slots:
            raise ValueError("Dry objective cannot also be an immersion override")
        self.limits.z.require(self.retract_z_m, "retract_z_m")
        self.limits.z.require(self.surface_window.minimum_m, "surface minimum")
        self.limits.z.require(self.surface_window.maximum_m, "surface maximum")
        for name in (
            "optics_timeout_s",
            "eject_timeout_s",
            "load_timeout_s",
            "bottom_timeout_s",
            "poll_s",
            "max_surface_change_m",
        ):
            positive(getattr(self, name), name)
        for name in ("approach_offset_m", "optics_settle_s", "motion_tolerance_m"):
            finite(getattr(self, name), name, minimum=0)
        if self.optics_settle_s >= self.optics_timeout_s:
            raise ValueError("Optics settle time must fit its operation timeout")

    def focus_start(self, surface_z_m: float | None) -> float:
        """Require a seed and approach from the configured side; never search blind."""
        if surface_z_m is None:
            raise ValueError("CD7 focusing requires a calibrated surface seed")
        self.surface_window.require(surface_z_m, "surface seed")
        return self.surface_window.require(
            surface_z_m + self.approach_offset_m, "focus start"
        )
