"""CD7 live carrier RPCs; distinct from experiment container configuration.

The supplied zenapi_sample_carrier_CD7.py example marks GetInfo,
GetCurrentContainer and MoveToContainer as CD7-only. Experiment-level
GetConfiguredContainers/activation operations are a separate API use case.
Offline WellPlate and carrier-template parsing stay in the general package.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from ..validation import finite, integer, positive


@dataclass(frozen=True)
class CarrierUnits:
    """Explicit verified source units; omitted units preserve raw diagnostics.

    Current generated APIs document meters. Older CD7 gateways have reported
    micrometers. Record the verified instrument/gateway in ``verified_for``.
    """

    thickness: Literal["m", "um"] | None = None
    skirt: Literal["m", "um"] | None = None
    verified_for: str = ""

    def __post_init__(self) -> None:
        if self.thickness not in (None, "m", "um") or self.skirt not in (
            None,
            "m",
            "um",
        ):
            raise ValueError("Carrier units must be m, um or unknown")
        if (
            self.thickness is not None or self.skirt is not None
        ) and not self.verified_for.strip():
            raise ValueError("Unit normalization requires verified_for provenance")

    def normalize(self, value: float, unit: str | None) -> float | None:
        return (
            None
            if unit is None
            else finite(value, "carrier length") * (1e-6 if unit == "um" else 1.0)
        )


@dataclass(frozen=True)
class CarrierInfo:
    """Live carrier snapshot with raw values and explicit normalization provenance."""

    name: str
    rows: int
    columns: int
    material: str
    thickness_raw: float
    skirt_raw: float
    refractive_index: float
    units: CarrierUnits = CarrierUnits()

    @property
    def thickness_m(self) -> float | None:
        return self.units.normalize(self.thickness_raw, self.units.thickness)

    @property
    def skirt_m(self) -> float | None:
        return self.units.normalize(self.skirt_raw, self.units.skirt)


@dataclass(frozen=True)
class CarrierBottom:
    """Validated positive bottom properties, in meters, for focus workflows."""

    name: str
    material: str
    thickness_m: float
    refractive_index: float
    provenance: str

    def __post_init__(self) -> None:
        positive(self.thickness_m, "bottom thickness_m")
        positive(self.refractive_index, "refractive_index")
        if (
            not self.name.strip()
            or not self.material.strip()
            or not self.provenance.strip()
        ):
            raise ValueError(
                "Carrier bottom requires name, material and unit provenance"
            )

    @classmethod
    def from_info(cls, info: CarrierInfo) -> CarrierBottom:
        if info.thickness_m is None:
            raise ValueError("Carrier bottom units have not been verified")
        return cls(
            info.name,
            info.material,
            info.thickness_m,
            info.refractive_index,
            info.units.verified_for,
        )


async def get_sample_carrier_info(
    service, *, units: CarrierUnits = CarrierUnits()
) -> CarrierInfo:
    """CD7 only: read live carrier data without motion or local-file access.

    Raw thickness/skirt are preserved. Normalize only with explicitly verified
    source units. Unsupported RPCs raise the existing compatibility error.
    """
    from ..compatibility import api_capabilities

    with api_capabilities("Sample carrier information", service, methods=("get_info",)):
        from zen_api.lm.hardware.v1 import SampleCarrierServiceGetInfoRequest

        info = await service.get_info(SampleCarrierServiceGetInfoRequest())
    return CarrierInfo(
        info.name,
        info.rows,
        info.columns,
        info.material,
        info.thickness,
        info.skirt,
        info.refractive_index,
        units,
    )


async def get_sample_carrier_name(service) -> str:
    """Read the configured carrier name without moving hardware."""
    return (await get_sample_carrier_info(service)).name


async def get_current_container(service) -> tuple[int, int] | None:
    """Read zero-based indices, or unknown for NOT_FOUND; CD7 only.

    The tested CD7 insert always reported NOT_FOUND, even after a move.
    """
    from grpclib.const import Status
    from grpclib.exceptions import GRPCError
    from ..compatibility import api_capabilities

    with api_capabilities(
        "Current sample container", service, methods=("get_current_container",)
    ):
        from zen_api.lm.hardware.v1 import (
            SampleCarrierServiceGetCurrentContainerRequest,
        )

        try:
            result = await service.get_current_container(
                SampleCarrierServiceGetCurrentContainerRequest()
            )
        except GRPCError as error:
            if error.status == Status.NOT_FOUND:
                return None
            raise
    return result.row_index, result.column_index


async def move_to_container(service, row_index: int, column_index: int) -> None:
    """CD7 only: basic, unguarded container navigation; does not retract Z or guard immersion.

    Validate indices against current carrier dimensions before moving. CD7
    retraction workflows are provided separately under ``cd7.motion``.
    """
    from ..compatibility import api_capabilities

    integer(row_index, "row_index")
    integer(column_index, "column_index")
    info = await get_sample_carrier_info(service)
    if row_index >= info.rows or column_index >= info.columns:
        raise ValueError(
            f"Container ({row_index}, {column_index}) outside {info.rows} x {info.columns}"
        )
    with api_capabilities(
        "Sample container movement", service, methods=("move_to_container",)
    ):
        from zen_api.lm.hardware.v1 import SampleCarrierServiceMoveToContainerRequest

        await service.move_to_container(
            SampleCarrierServiceMoveToContainerRequest(
                row_index=row_index, column_index=column_index
            )
        )
