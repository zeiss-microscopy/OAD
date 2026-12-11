"""Portable validation for explicit instrument policies. All distances are meters."""

from dataclasses import dataclass
from math import isfinite
from numbers import Integral, Real


def finite(
    value: Real,
    name: str,
    *,
    minimum: float | None = None,
    maximum: float | None = None,
) -> float:
    """Validate a real, finite number; booleans are never coordinates or times."""
    if isinstance(value, bool) or not isinstance(value, Real) or not isfinite(value):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    result = float(value)
    if (
        minimum is not None
        and result < minimum
        or maximum is not None
        and result > maximum
    ):
        raise ValueError(f"{name} is outside [{minimum}, {maximum}]: {value!r}")
    return result


def positive(value: Real, name: str) -> float:
    """Validate a finite number strictly greater than zero."""
    result = finite(value, name, minimum=0)
    if result == 0:
        raise ValueError(f"{name} must be positive")
    return result


def integer(value: int, name: str, *, minimum: int = 0) -> int:
    """Validate an integer index/count, excluding bool and integral floats."""
    if isinstance(value, bool) or not isinstance(value, Integral) or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}, got {value!r}")
    return int(value)


def boolean(value: bool, name: str) -> bool:
    """Require an actual bool for options authorizing partial or destructive work."""
    if not isinstance(value, bool):
        raise ValueError(f"{name} must be a bool, got {value!r}")
    return value


@dataclass(frozen=True)
class AxisRange:
    """Explicit calibrated bounds for one axis, in meters."""

    minimum_m: float
    maximum_m: float

    def __post_init__(self) -> None:
        finite(self.minimum_m, "minimum_m")
        finite(self.maximum_m, "maximum_m", minimum=self.minimum_m)

    def require(self, value: float, name: str) -> float:
        """Return a coordinate after checking it against this range."""
        return finite(value, name, minimum=self.minimum_m, maximum=self.maximum_m)


@dataclass(frozen=True)
class TravelLimits:
    """Instrument-specific bounds; these are not a collision model."""

    x: AxisRange
    y: AxisRange
    z: AxisRange

    def require_xy(self, x_m: float, y_m: float) -> None:
        self.x.require(x_m, "x_m")
        self.y.require(y_m, "y_m")


class ImmersionObjectiveActive(RuntimeError):
    """A configured operation would retract an active immersion objective."""
