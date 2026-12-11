"""CD7-oriented optional local diagnostics and validated live bottom checks.

ZEN log/options formats are version-sensitive. File evidence is read-only and
never presented as a substitute for current gateway state. Units are meters.
"""

# Adapted from SmartMic, Copyright (c) 2026 ETH Zurich (ScopeM), MIT License.
import asyncio
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .sample_carrier import CarrierBottom, CarrierUnits, get_sample_carrier_info
from ..validation import finite, positive


@dataclass(frozen=True)
class BottomEvidence:
    path: Path
    timestamp: datetime
    material: str
    thickness_m: float
    software_context: str

    def __post_init__(self) -> None:
        if self.timestamp.tzinfo is None:
            raise ValueError("Bottom evidence requires a timezone-aware timestamp")
        finite(self.thickness_m, "logged thickness_m", minimum=0)
        if not self.material.strip() or not self.software_context.strip():
            raise ValueError(
                "Bottom evidence requires material and software provenance"
            )


@dataclass(frozen=True)
class ImmersionOptions:
    """Distinct UI options and service options; either source may be absent."""

    user_options_path: Path | None
    user_options: dict[str, str] | None
    service_options: dict[str, str] | None
    service_timestamp: str | None


def parse_df_bottom(
    text: str, *, path: Path, software_context: str
) -> BottomEvidence | None:
    """Parse the last timezone-qualified bottom event (logged thickness is nm)."""
    pattern = r'timestamp="([^"]+)"[^>]*><message>[^<]*MtbBottomPropertiesChangedEvent\(\): material = ([^,<]+), thickness = (-?\d+)'
    matches = re.findall(pattern, text)
    for stamp, material, nm in reversed(matches):
        try:
            timestamp = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        except ValueError:
            continue
        if timestamp.tzinfo is not None:
            return BottomEvidence(
                path, timestamp, material.strip(), int(nm) * 1e-9, software_context
            )
    return None


def read_df_bottom(
    paths,
    *,
    software_context: str,
    not_before: datetime,
    max_age_s: float = 300,
    now: datetime | None = None,
) -> BottomEvidence | None:
    """Read bounded local log tails and return fresh evidence, or unknown.

    Explicit session/load start and age bounds prevent stale rotated events
    from authorizing a new workflow. All datetime inputs must be timezone aware.
    """
    positive(max_age_s, "max_age_s")
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None or not_before.tzinfo is None:
        raise ValueError("Evidence freshness requires timezone-aware datetimes")
    candidates = []
    for raw_path in paths:
        path = Path(raw_path)
        try:
            with path.open("rb") as stream:
                stream.seek(0, 2)
                stream.seek(max(0, stream.tell() - 4 * 1024 * 1024))
                text = stream.read().decode("utf-8", errors="replace")
        except OSError:
            continue
        evidence = parse_df_bottom(text, path=path, software_context=software_context)
        if (
            evidence is not None
            and evidence.timestamp >= not_before
            and 0 <= (now - evidence.timestamp).total_seconds() <= max_age_s
        ):
            candidates.append(evidence)
    return max(candidates, key=lambda e: e.timestamp) if candidates else None


def read_auto_immersion_settings(
    user_options_path: str | Path | None = None,
    service_log_path: str | Path | None = None,
) -> ImmersionOptions:
    """Read explicit local sources without guessing user paths or changing settings."""

    def read(path):
        try:
            if path is None:
                return ""
            with Path(path).open("rb") as stream:
                stream.seek(0, 2)
                stream.seek(max(0, stream.tell() - 4 * 1024 * 1024))
                return stream.read().decode("utf-8-sig", errors="replace")
        except OSError:
            return ""

    entries = re.findall(
        r'<OptionEntry\s+Name="([^"]+)"\s+Value="([^"]*)"', read(user_options_path)
    )
    ui = {k: v for k, v in entries if "Immersion" in k}
    events = re.findall(
        r'<event\b[^>]*timestamp="([^"]+)"[^>]*>(.*?)</event>',
        read(service_log_path),
        re.DOTALL,
    )
    service, timestamp = None, None
    for stamp, body in reversed(events):
        request = re.search(
            r'<ServiceRequest\b[^>]*\bId="SetServiceOptions"[^>]*>(.*?)</ServiceRequest>',
            body,
            re.DOTALL,
        )
        if request is None:
            continue
        parsed = {
            k: v
            for k, v in re.findall(r"<(\w+)>([^<]*)</\1>", request.group(1))
            if "Immersion" in k
        }
        if parsed:
            service, timestamp = parsed, stamp
            break
    return ImmersionOptions(
        Path(user_options_path) if user_options_path is not None else None,
        ui or None,
        service,
        timestamp,
    )


async def carrier_bottom(service, *, units: CarrierUnits) -> CarrierBottom:
    """Read and validate finite positive live bottom data with explicit units."""
    return CarrierBottom.from_info(await get_sample_carrier_info(service, units=units))


def _same_bottom(a: CarrierBottom, b: CarrierBottom, tolerance_m: float) -> bool:
    return (
        a.name == b.name
        and a.material.casefold() == b.material.casefold()
        and abs(a.thickness_m - b.thickness_m) <= tolerance_m
        and abs(a.refractive_index - b.refractive_index) <= 1e-6
    )


async def check_carrier_for_df(
    service,
    *,
    units: CarrierUnits,
    expected_material: str | None = None,
    thickness_range_m: tuple[float, float] | None = None,
    evidence: BottomEvidence | None = None,
    evidence_not_before: datetime | None = None,
    evidence_max_age_s: float = 300,
    tolerance_m: float = 0.5e-6,
) -> CarrierBottom:
    """Check live carrier properties; optional file evidence must be fresh.

    Missing evidence stays unknown. Supplying evidence requires an explicit
    freshness boundary; it is compared to, never substituted for, live data.
    """
    finite(tolerance_m, "tolerance_m", minimum=0)
    if thickness_range_m is not None:
        lo, hi = thickness_range_m
        positive(lo, "minimum thickness_m")
        finite(hi, "maximum thickness_m", minimum=lo)
    if evidence is not None:
        positive(evidence_max_age_s, "evidence_max_age_s")
        now = datetime.now(timezone.utc)
        if (
            evidence_not_before is None
            or evidence_not_before.tzinfo is None
            or evidence.timestamp < evidence_not_before
            or evidence.timestamp > now
            or (now - evidence.timestamp).total_seconds() > evidence_max_age_s
        ):
            raise ValueError(
                "Bottom log evidence is stale or has no freshness boundary"
            )
    bottom = await carrier_bottom(service, units=units)
    if (
        expected_material is not None
        and bottom.material.casefold() != expected_material.casefold()
    ):
        raise ValueError("Live carrier bottom material differs from expected material")
    if (
        thickness_range_m is not None
        and not thickness_range_m[0] <= bottom.thickness_m <= thickness_range_m[1]
    ):
        raise ValueError("Live carrier bottom thickness is outside expected range")
    if evidence is not None and (
        evidence.material.casefold() != bottom.material.casefold()
        or abs(evidence.thickness_m - bottom.thickness_m) > tolerance_m
    ):
        raise ValueError("Fresh DF bottom log evidence disagrees with live carrier")
    return bottom


async def wait_for_df_bottom(
    service,
    *,
    units: CarrierUnits,
    timeout_s: float = 60,
    poll_s: float = 0.5,
    tolerance_m: float = 0.5e-6,
    expected_material: str | None = None,
) -> CarrierBottom:
    """CD7 post-load check: require two consecutive stable positive live reads.

    Zero thickness is a loading state. Other invalid values and RPC failures
    propagate. The deadline covers reads and sleeps, without hardware retries.
    """
    positive(timeout_s, "timeout_s")
    positive(poll_s, "poll_s")
    finite(tolerance_m, "tolerance_m", minimum=0)
    previous = None
    async with asyncio.timeout(timeout_s):
        while True:
            info = await get_sample_carrier_info(service, units=units)
            thickness = info.thickness_m
            if thickness is None:
                raise ValueError("Bottom readiness requires verified units")
            if finite(thickness, "bottom thickness_m", minimum=0) == 0:
                previous = None
            else:
                bottom = CarrierBottom.from_info(info)
                if (
                    expected_material is not None
                    and bottom.material.casefold() != expected_material.casefold()
                ):
                    raise ValueError("Unexpected loaded carrier material")
                if previous is not None and _same_bottom(previous, bottom, tolerance_m):
                    return bottom
                previous = bottom
            await asyncio.sleep(poll_s)
