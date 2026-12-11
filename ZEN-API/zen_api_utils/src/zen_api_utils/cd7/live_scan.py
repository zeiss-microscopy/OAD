"""CD7 only — LiveScanService sample handling, not live image streaming.

Tray functions here are RAW, UNGUARDED RPC wrappers. Use cd7.procedures for
idle checks, profile-based optics changes, state invalidation and readiness.
"""

# Adapted from SmartMic, Copyright (c) 2026 ETH Zurich (ScopeM), MIT License.
from dataclasses import dataclass, fields

from ..compatibility import api_capabilities
from ..sample_carrier import strip_czsht
from ..validation import positive


@dataclass(frozen=True)
class LiveScanConfiguration:
    """Snapshot of the 11 current CD7 load/prescan configuration fields."""

    sample_holder_template: str
    live_scan_detection: bool
    measure_bottom_thickness: bool
    determine_bottom_material: bool
    create_carrier_overview: bool
    read_barcodes: bool
    use_left_barcode: bool
    use_right_barcode: bool
    automatic_live_scan_calibration: bool
    refractive_index: float
    material: str


async def get_live_scan_configuration(service) -> LiveScanConfiguration:
    """CD7 only: read configuration without motion or setting changes."""
    with api_capabilities(
        "CD7 only — LiveScan configuration", service, methods=("get_configuration",)
    ):
        from zen_api.lm.live_scan.v1 import LiveScanServiceGetConfigurationRequest

        response = await service.get_configuration(
            LiveScanServiceGetConfigurationRequest()
        )
        names = tuple(f.name for f in fields(LiveScanConfiguration))
        with api_capabilities(
            "CD7 LiveScan configuration fields", response.config, members=names
        ):
            return LiveScanConfiguration(
                **{name: getattr(response.config, name) for name in names}
            )


def format_live_scan_configuration(
    config: LiveScanConfiguration, carrier: str | None = None
) -> str:
    """Format read-only CD7 configuration and any carrier-template mismatch."""
    flags = [
        f.name for f in fields(config) if isinstance(getattr(config, f.name), bool)
    ]
    line = (
        f"CD7 LiveScan template={config.sample_holder_template!r}, material={config.material}, "
        f"RI={config.refractive_index}; on: "
        + ", ".join(n for n in flags if getattr(config, n))
        + "; off: "
        + ", ".join(n for n in flags if not getattr(config, n))
    )
    if carrier is not None and strip_czsht(
        config.sample_holder_template
    ) != strip_czsht(carrier):
        line += f"; MISMATCH: configured carrier={carrier!r}"
    return line


async def eject_tray(service, *, timeout_s: float = 120) -> list[str]:
    """CD7 only: RAW eject, without idle or immersion guards; keep notifications."""
    positive(timeout_s, "timeout_s")
    with api_capabilities(
        "CD7 only — LiveScan eject", service, methods=("eject_tray",)
    ):
        from zen_api.lm.live_scan.v1 import LiveScanServiceEjectTrayRequest

        response = await service.eject_tray(
            LiveScanServiceEjectTrayRequest(), timeout=timeout_s
        )
    return list(response.notifications)


async def load_tray_and_prescan(service, *, timeout_s: float = 600) -> list[str]:
    """CD7 only: RAW load/prescan; does not restore optics or establish readiness."""
    positive(timeout_s, "timeout_s")
    with api_capabilities(
        "CD7 only — LiveScan load/prescan", service, methods=("load_tray_and_prescan",)
    ):
        from zen_api.lm.live_scan.v1 import LiveScanServiceLoadTrayAndPrescanRequest

        response = await service.load_tray_and_prescan(
            LiveScanServiceLoadTrayAndPrescanRequest(), timeout=timeout_s
        )
    return list(response.notifications)
