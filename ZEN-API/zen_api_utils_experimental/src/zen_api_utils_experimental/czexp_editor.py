"""Experimental CZEXP XML editing: unsupported by ZEISS; use at your own risk.

Importantly, this module does not validate the physical safety of any generated
acquisition plan. Potential collisions, sample damage, or other hazards must be evaluated by the user.

Validate every generated file in ZEN and on the intended instrument before
acquisition. Offline structural validation cannot establish physical safety.
"""

# Adapted from SmartMic, Copyright (c) 2026 ETH Zurich (ScopeM), MIT License.
import codecs
import copy
from functools import wraps
import os
from pathlib import Path
import re
import tempfile
import uuid
import warnings
import xml.etree.ElementTree as ET

from zen_api_utils.extract_czexp_plan import extract_plan_xml, is_active
from zen_api_utils.validation import TravelLimits, boolean, finite, integer, positive

DISCLAIMER = "Experimental XML modification is not officially supported by ZEISS. Use at your own risk; validate in ZEN before acquisition."


class ExperimentalXmlWarning(RuntimeWarning):
    """An explicitly opted-in, unsupported XML modification was requested."""


def experimental(function):
    """Mark and warn on each public XML modification operation."""

    @wraps(function)
    def wrapped(*args, **kwargs):
        warnings.warn(DISCLAIMER, ExperimentalXmlWarning, stacklevel=2)
        return function(*args, **kwargs)

    wrapped.__experimental__ = True
    wrapped.__doc__ = (
        "EXPERIMENTAL — unsupported by ZEISS; use at your own risk.\n\n"
        + (function.__doc__ or "")
    )
    return wrapped


def _owned(root, tag, *, used_only=False):
    """Scope traversal to active nodes, excluding embedded experiments."""
    found = []

    def visit(node):
        if node.tag == "Experiment" or not is_active(node):
            return
        if (
            used_only
            and (node.findtext("IsUsedForAcquisition") or "true").strip().lower()
            != "true"
        ):
            return
        if node.tag == tag:
            found.append(node)
        for child in node:
            visit(child)

    visit(root)
    return found


def _one(nodes, description):
    if len(nodes) != 1:
        raise ValueError(
            f"Expected one {description} in selected block; found {len(nodes)}"
        )
    return nodes[0]


def _required(node, tag):
    result = node.find(tag)
    if result is None:
        raise ValueError(f"Missing {tag} under {node.tag}")
    return result


def _pair(text, name):
    parts = (text or "").split(",")
    if len(parts) != 2:
        raise ValueError(f"{name} must contain exactly two numbers")
    return tuple(finite(float(part), name) for part in parts)


def _at(nodes, index):
    integer(index, "region index")
    if index >= len(nodes):
        raise ValueError(f"Region index {index} outside {len(nodes)} regions")
    return nodes[index]


def _block(root, index):
    integer(index, "block_index")
    blocks = root.find("ExperimentBlocks")
    if blocks is None:
        raise ValueError(
            "Only explicit ExperimentBlocks/AcquisitionBlock layouts are supported"
        )
    active = [b for b in blocks.findall("AcquisitionBlock") if is_active(b)]
    return _at(active, index)


def _detector(block):
    return _one(
        [d for d in _owned(block, "Detector") if d.get("Id") == "MTBLSMImagingDevice"],
        "LSM detector",
    )


def _stack(block):
    return _one(
        [
            s
            for s in _owned(block, "ZStackSetup")
            if s.find("First") is not None and s.find("Last") is not None
        ],
        "Z-stack setup",
    )


def _distance(stack, tag):
    return _required(_required(_required(stack, tag), "Distance"), "Value")


def _mode(block):
    values = {
        (n.text or "").strip()
        for n in _owned(block, "FocusZStackMode")
        if (n.text or "").strip()
    }
    if len(values) > 1:
        raise ValueError("Conflicting FocusZStackMode values")
    return next(iter(values), None)


def _require_mode(block, expected):
    if expected not in ("CurrentZ", "FixedZ") or _mode(block) != expected:
        raise ValueError(
            f"Expected explicit FocusZStackMode {expected!r}, found {_mode(block)!r}"
        )


def _focus_strategy(block):
    setups = _owned(block, "FocusSetup")
    if not setups:
        return None
    setup = _one(setups, "focus setup")
    strategy = setup.find("FocusStrategy")
    if strategy is None or not is_active(strategy):
        return None
    result = {
        tag: (strategy.findtext(tag) or "").strip()
        for tag in ("Method", "SearchAction", "SurfaceMode")
    }
    return (
        result if any(v.lower() not in ("", "none") for v in result.values()) else None
    )


def _require_no_search(block):
    strategy = _focus_strategy(block)
    if strategy is not None and strategy["SearchAction"].lower() not in ("", "none"):
        raise ValueError(
            "Focus strategy runs a search while this edit supplies target Z"
        )


def _runnable(block):
    if _owned(block, "TilesSetup") and not (
        _owned(block, "SingleTileRegion", used_only=True)
        or _owned(block, "TileRegion", used_only=True)
    ):
        raise ValueError("Tiles is enabled but no active acquisition region is present")


class CzexpEditor:
    """Opt-in, transactional editor for one active acquisition block.

    Input XML and every other block remain unchanged by failed operations.
    Acquisition positions use XML micrometers; ZStack Distance/Value fields
    use meters for the supported layout. Public coordinate inputs are meters
    except names explicitly suffixed _um. Embedded SWAF experiments are skipped.
    """

    def __init__(
        self,
        xml: str,
        *,
        block_index: int = 0,
        limits: TravelLimits | None = None,
        frame_bounds: tuple[int, int] | None = None,
    ):
        self._root = ET.fromstring(
            xml, parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
        )
        _block(self._root, block_index)
        extract_plan_xml(xml)
        if frame_bounds is not None:
            integer(frame_bounds[0], "minimum frame", minimum=1)
            integer(frame_bounds[1], "maximum frame", minimum=frame_bounds[0])
        self.block_index, self.limits, self.frame_bounds = (
            block_index,
            limits,
            frame_bounds,
        )

    @classmethod
    def from_file(cls, source: str | Path, **kwargs):
        """Read a base experiment without modifying it."""
        return cls(Path(source).read_text(encoding="utf-8-sig"), **kwargs)

    @property
    def xml(self) -> str:
        """Read the full current XML without exposing mutable internal elements."""
        return ET.tostring(self._root, encoding="unicode")

    @property
    def plan(self) -> dict:
        """Read acquisition metadata using the base package's existing parser."""
        return extract_plan_xml(self.xml)

    def _apply(self, operation):
        candidate = copy.deepcopy(self._root)
        result = operation(_block(candidate, self.block_index))
        extract_plan_xml(ET.tostring(candidate, encoding="unicode"))
        self._root = candidate
        return result

    def _position(self, x_m, y_m, z_m):
        finite(x_m, "x_m")
        finite(y_m, "y_m")
        if z_m is not None:
            finite(z_m, "z_m")
        if self.limits is not None:
            self.limits.require_xy(x_m, y_m)
            if z_m is not None:
                self.limits.z.require(z_m, "z_m")

    def _set_position(self, block, x_m, y_m, z_m, index):
        self._position(x_m, y_m, z_m)
        region = _at(_owned(block, "SingleTileRegion", used_only=True), index)
        for tag, value in (("X", x_m), ("Y", y_m), ("Z", z_m)):
            if value is not None:
                _required(region, tag).text = repr(float(value) * 1e6)

    def get_focus_strategy(self):
        return _focus_strategy(_block(self._root, self.block_index))

    def require_no_focus_search(self) -> None:
        _require_no_search(_block(self._root, self.block_index))

    def require_runnable_tiles(self) -> None:
        _runnable(_block(self._root, self.block_index))

    def get_focus_z_stack_mode(self) -> str | None:
        return _mode(_block(self._root, self.block_index))

    def require_focus_z_stack_mode(self, expected: str) -> None:
        _require_mode(_block(self._root, self.block_index), expected)

    def is_zstack_center_mode(self) -> bool:
        return (
            _stack(_block(self._root, self.block_index)).findtext("IsCenterMode") or ""
        ).lower() == "true"

    def get_zstack_interval_m(self) -> float:
        return positive(
            float(
                _distance(_stack(_block(self._root, self.block_index)), "Interval").text
            ),
            "interval_m",
        )

    def get_lsm_pixel_size_um(self) -> float:
        detector = _detector(_block(self._root, self.block_index))
        rect, _ = _pair(
            _required(detector, "ScaledImageRectangleSize").text, "rectangle"
        )
        frame, _ = _pair(_required(detector, "FrameSize").text, "frame")
        return positive(rect, "rectangle") / positive(frame, "frame")

    def get_tile_region_centers(self) -> dict[str, tuple[float, float]]:
        regions = _owned(
            _block(self._root, self.block_index), "TileRegion", used_only=True
        )
        result = {}
        for region in regions:
            name = region.get("Name")
            if not name or name in result:
                raise ValueError("Tile region names must be unique and nonempty")
            result[name] = tuple(
                v * 1e-6
                for v in _pair(_required(region, "CenterPosition").text, "center")
            )
        return result

    def get_tile_region_shape_ids(self) -> dict[str, str | None]:
        self.get_tile_region_centers()  # validate names
        return {
            r.get("Name"): r.findtext("TemplateShapeId")
            for r in _owned(
                _block(self._root, self.block_index), "TileRegion", used_only=True
            )
        }

    @experimental
    def set_position(
        self,
        x_m: float,
        y_m: float,
        z_m: float | None = None,
        *,
        position_index: int = 0,
    ) -> None:
        """Update one active single-position region with explicit meter inputs."""
        self._apply(lambda b: self._set_position(b, x_m, y_m, z_m, position_index))

    @experimental
    def add_single_tile_region(
        self,
        x_m: float,
        y_m: float,
        z_m: float,
        *,
        name: str = "P1",
        container_index: int = 0,
    ) -> str:
        """Append a uniquely identified region to an explicitly selected container."""
        self._position(x_m, y_m, z_m)
        if not name.strip():
            raise ValueError("Position name is required")

        def edit(block):
            container = _at(
                _owned(block, "SingleTileRegions", used_only=True), container_index
            )
            region_id = str(uuid.uuid4().int)
            region = ET.SubElement(
                container, "SingleTileRegion", Name=name, Id=region_id
            )
            for tag, value in (("X", x_m), ("Y", y_m), ("Z", z_m)):
                ET.SubElement(region, tag).text = repr(float(value) * 1e6)
            ET.SubElement(region, "IsUsedForAcquisition").text = "true"
            ET.SubElement(region, "AdditionalValues")
            return region_id

        return self._apply(edit)

    @experimental
    def set_tile_region_center(
        self, x_m: float, y_m: float, z_m: float | None = None, *, region_index: int = 0
    ) -> None:
        """Update one stitching region center; preserve its name/container link."""
        self._position(x_m, y_m, z_m)

        def edit(block):
            region = _at(_owned(block, "TileRegion", used_only=True), region_index)
            _required(region, "CenterPosition").text = f"{x_m * 1e6!r},{y_m * 1e6!r}"
            if z_m is not None:
                _required(region, "Z").text = repr(z_m * 1e6)

        self._apply(edit)

    @experimental
    def retarget_tile_region(
        self,
        name: str,
        x_m: float,
        y_m: float,
        z_m: float | None = None,
        *,
        shape_id: str | None = None,
        region_index: int = 0,
    ) -> None:
        """Retarget center/name and explicit one-based row-column container link."""
        self._position(x_m, y_m, z_m)
        if (
            not name.strip()
            or shape_id is not None
            and re.fullmatch(r"[1-9]\d*-[1-9]\d*", shape_id) is None
        ):
            raise ValueError(
                "Require a name and, if supplied, a one-based row-column shape_id"
            )

        def edit(block):
            region = _at(_owned(block, "TileRegion", used_only=True), region_index)
            shape = region.find("TemplateShapeId")
            if shape is not None and shape_id is None:
                raise ValueError(
                    "Retargeting a linked region requires the target shape_id"
                )
            _required(region, "CenterPosition").text = f"{x_m * 1e6!r},{y_m * 1e6!r}"
            if z_m is not None:
                _required(region, "Z").text = repr(z_m * 1e6)
            region.set("Name", name)
            if shape_id is not None:
                if shape is None:
                    shape = ET.SubElement(region, "TemplateShapeId")
                shape.text = shape_id

        self._apply(edit)

    @experimental
    def clear_single_tile_regions(self) -> int:
        """Clear single positions in the selected block, leaving other blocks intact."""

        def edit(block):
            count = 0
            for container in _owned(block, "SingleTileRegions"):
                for child in list(container):
                    if child.tag == "SingleTileRegion":
                        container.remove(child)
                        count += 1
            return count

        return self._apply(edit)

    def _set_stack(self, block, first_m, last_m, interval_m, expected_mode):
        _require_mode(block, expected_mode)
        finite(first_m, "first_m")
        finite(last_m, "last_m", minimum=first_m)
        if self.limits is not None and expected_mode == "FixedZ":
            self.limits.z.require(first_m, "first_m")
            self.limits.z.require(last_m, "last_m")
        stack = _stack(block)
        step = positive(
            (
                interval_m
                if interval_m is not None
                else float(_distance(stack, "Interval").text)
            ),
            "interval_m",
        )
        _distance(stack, "First").text = repr(float(first_m))
        _distance(stack, "Last").text = repr(float(last_m))
        _distance(stack, "Interval").text = repr(step)

    @experimental
    def set_zstack_range(
        self,
        first_m: float,
        last_m: float,
        *,
        expected_mode: str,
        interval_m: float | None = None,
    ) -> None:
        """Set validated stack distances; absolute/relative mode must be explicit."""
        self._apply(
            lambda b: self._set_stack(b, first_m, last_m, interval_m, expected_mode)
        )

    def _crop(
        self, block, target_fov_um, frame_size, allow_frame_clamp, allow_fov_exceeds_max
    ):
        boolean(allow_frame_clamp, "allow_frame_clamp")
        boolean(allow_fov_exceeds_max, "allow_fov_exceeds_max")
        positive(target_fov_um, "target_fov_um")
        detector = _detector(block)
        frame_x, frame_y = _pair(_required(detector, "FrameSize").text, "FrameSize")
        rect_x, rect_y = _pair(
            _required(detector, "ScaledImageRectangleSize").text, "rectangle"
        )
        zoom_x, zoom_y = _pair(_required(detector, "Zoom").text, "zoom")
        maximum_x, maximum_y = _pair(
            _required(detector, "ScaledMaxImageSize").text, "maximum rectangle"
        )
        sampling = positive(float(_required(detector, "Sampling").text), "sampling")
        for value in (
            frame_x,
            frame_y,
            rect_x,
            rect_y,
            zoom_x,
            zoom_y,
            maximum_x,
            maximum_y,
        ):
            positive(value, "base crop parameter")
        if (
            frame_x != frame_y
            or rect_x != rect_y
            or zoom_x != zoom_y
            or maximum_x != maximum_y
        ):
            raise ValueError("Only square isotropic LSM crops are supported")
        bounds = self.frame_bounds
        if bounds is None:
            lo, hi = (
                detector.findtext("FrameSizeMin"),
                detector.findtext("FrameSizeMax"),
            )
            if lo is None or hi is None:
                raise ValueError(
                    "Template lacks frame limits; provide explicit frame_bounds"
                )
            bounds = int(lo), int(hi)
            integer(bounds[0], "frame minimum", minimum=1)
            integer(bounds[1], "frame maximum", minimum=bounds[0])
        pixel = rect_x / frame_x
        requested = (
            integer(frame_size, "frame_size", minimum=1)
            if frame_size is not None
            else max(1, round(target_fov_um / pixel))
        )
        actual = min(bounds[1], max(bounds[0], requested))
        if actual != requested and not allow_frame_clamp:
            raise ValueError("Requested frame exceeds configured frame bounds")
        exceeds = target_fov_um > maximum_x
        if exceeds and not allow_fov_exceeds_max:
            raise ValueError(
                "Requested FOV exceeds template scaled maximum; explicit opt-in required"
            )
        new_zoom = zoom_x * rect_x / target_fov_um
        new_sampling = sampling * actual / (target_fov_um / pixel)
        _required(detector, "FrameSize").text = f"{actual},{actual}"
        _required(detector, "Zoom").text = f"{new_zoom!r},{new_zoom!r}"
        _required(detector, "Sampling").text = repr(new_sampling)
        _required(detector, "SamplingMode").text = "User"
        _required(detector, "ScaledImageRectangleSize").text = (
            f"{target_fov_um!r},{target_fov_um!r}"
        )
        offset = (maximum_x - target_fov_um) / 2
        if detector.find("ScaledImageRectangle") is not None:
            detector.find("ScaledImageRectangle").text = (
                f"{offset!r},{offset!r},{target_fov_um!r},{target_fov_um!r}"
            )
        pixel_um = target_fov_um / actual
        frame_offset = (maximum_x / pixel_um - actual) / 2
        for tag in ("Frame", "ImageFrame"):
            if detector.find(tag) is not None:
                detector.find(tag).text = (
                    f"{frame_offset!r},{frame_offset!r},{actual},{actual}"
                )
        return {
            "requested_fov_um": target_fov_um,
            "actual_fov_um": target_fov_um,
            "requested_frame": requested,
            "actual_frame": actual,
            "frame_clamped": actual != requested,
            "fov_exceeds_scaled_max": exceeds,
            "pixel_um": pixel_um,
            "zoom": new_zoom,
            "sampling": new_sampling,
        }

    @experimental
    def fit_lsm_crop(
        self,
        target_fov_um: float,
        *,
        frame_size: int | None = None,
        allow_frame_clamp: bool = False,
        allow_fov_exceeds_max: bool = False,
    ) -> dict:
        """Fit an LSM crop with explicit template/calibration constraints."""
        return self._apply(
            lambda b: self._crop(
                b, target_fov_um, frame_size, allow_frame_clamp, allow_fov_exceeds_max
            )
        )

    @experimental
    def set_lsm_sampling_mode_user(self) -> None:
        """Select explicit User sampling on the selected LSM detector."""
        self._apply(
            lambda b: setattr(_required(_detector(b), "SamplingMode"), "text", "User")
        )

    @experimental
    def set_lsm_scan_speed_max(self) -> None:
        """Request maximum LSM scan speed; actual hardware behavior is unverified."""
        self._apply(
            lambda b: setattr(
                _required(_detector(b), "IsMaxScanSpeedSet"), "text", "true"
            )
        )

    @experimental
    def set_run_mode_lock(self) -> None:
        """Remove optimization/adaptation flags in the selected block only."""

        def edit(block):
            node = _required(block, "RunMode")
            drop = {
                "OptimizeBeforePerformEnabled",
                "ValidateAndAdaptBeforePerformEnabled",
            }
            node.text = ",".join(
                v.strip()
                for v in (node.text or "").split(",")
                if v.strip() and v.strip() not in drop
            )

        self._apply(edit)

    @experimental
    def fit_lsm_stack_to_box(
        self,
        center_m: tuple[float, float, float],
        size_m: tuple[float, float, float],
        *,
        expected_mode: str,
        xy_margin_m: float = 0,
        z_margin_m: float = 0,
        z_step_m: float | None = None,
        frame_size: int | None = None,
    ) -> dict:
        """Fit a positioned, bounded stack transactionally; no implicit focus search.

        Requires exactly one active single-position region. Refuses existing
        stitching regions rather than leave a second acquisition geometry.
        """
        cx, cy, cz = center_m
        sx, sy, sz = size_m
        self._position(cx, cy, cz)
        for name, value in (("sx", sx), ("sy", sy), ("sz", sz)):
            positive(value, name)
        finite(xy_margin_m, "xy_margin_m", minimum=0)
        finite(z_margin_m, "z_margin_m", minimum=0)
        half = sz / 2 + z_margin_m
        if self.limits is not None:
            self.limits.require_xy(cx - sx / 2 - xy_margin_m, cy - sy / 2 - xy_margin_m)
            self.limits.require_xy(cx + sx / 2 + xy_margin_m, cy + sy / 2 + xy_margin_m)
            self.limits.z.require(cz - half, "stack minimum")
            self.limits.z.require(cz + half, "stack maximum")

        def edit(block):
            _runnable(block)
            _require_no_search(block)
            _one(
                _owned(block, "SingleTileRegion", used_only=True),
                "active single-position region",
            )
            if _owned(block, "TileRegion", used_only=True):
                raise ValueError(
                    "Box fitting does not support an additional stitching region"
                )
            self._set_position(block, cx, cy, cz, 0)
            first, last = (
                (-half, half) if expected_mode == "CurrentZ" else (cz - half, cz + half)
            )
            self._set_stack(block, first, last, z_step_m, expected_mode)
            report = self._crop(
                block, (max(sx, sy) + 2 * xy_margin_m) * 1e6, frame_size, False, False
            )
            report.update(first_m=first, last_m=last, focus_z_stack_mode=expected_mode)
            return report

        return self._apply(edit)

    @experimental
    def save(self, destination: str | Path, *, overwrite: bool = False) -> Path:
        """Reparse and atomically save; never overwrite an existing file by default."""
        boolean(overwrite, "overwrite")
        self.require_runnable_tiles()
        extract_plan_xml(self.xml)
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(
                dir=destination.parent,
                prefix=destination.name + ".",
                suffix=".tmp",
                delete=False,
            ) as stream:
                temporary = Path(stream.name)
                stream.write(
                    codecs.BOM_UTF8
                    + ET.tostring(self._root, encoding="utf-8", xml_declaration=True)
                )
                stream.flush()
                os.fsync(stream.fileno())
            extract_plan_xml(temporary.read_text(encoding="utf-8-sig"))
            if overwrite:
                os.replace(temporary, destination)
            else:
                os.link(
                    temporary, destination
                )  # atomic no-overwrite, same directory/filesystem
            return destination
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
