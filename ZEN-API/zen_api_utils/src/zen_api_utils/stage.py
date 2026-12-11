# -*- coding: utf-8 -*-

#################################################################
# File        : stage.py
# Institution : Carl Zeiss Microscopy GmbH
#
#
# Copyright(c) 2025 Carl Zeiss AG, Germany. All Rights Reserved.
#
# Permission is granted to use, modify and distribute this code,
# as long as this copyright notice remains part of the code.
#################################################################

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from zen_api_utils.compatibility import api_capabilities, api_operation

with api_capabilities("Stage and focus control"):
    from zen_api.hardware.v1 import (
        AxisIdentifier,
        SimpleStageServiceGetPositionRequest,
        SimpleStageServiceMoveToRequest,
        SimpleStageServiceStub,
        StageServiceGetStagePositionResponse,
    )

    from zen_api.lm.hardware.v1 import (
        FocusServiceGetPositionRequest,
        FocusServiceMoveToRequest,
        FocusServiceStub,
    )

from zen_api_utils.misc import set_logging

logger = set_logging()


class AxisPositions:
    def __init__(self, response: StageServiceGetStagePositionResponse) -> None:
        positions = {axis.axis: axis.position for axis in response.axis_positions}
        try:
            self.X = positions[AxisIdentifier.X]
            self.Y = positions[AxisIdentifier.Y]
        except KeyError as error:
            raise ValueError(f"Stage response is missing axis {error.args[0]}") from error


@dataclass
class PosXYZ:
    """Mutable stage position in meters with read-only micron conversions.

    Attributes:
        x_meter (float): The x-coordinate in meters.
        y_meter (float): The y-coordinate in meters.
        z_meter (float | None): The optional z-coordinate in meters.
        x_micron (float): The current x-coordinate in microns.
        y_micron (float): The current y-coordinate in microns.
        z_micron (float | None): The current z-coordinate in microns, or None.
    """

    x_meter: float
    y_meter: float
    z_meter: float | None = None

    @property
    def x_micron(self) -> float:
        """Current x-coordinate in microns."""
        return self.x_meter * 1e6

    @property
    def y_micron(self) -> float:
        """Current y-coordinate in microns."""
        return self.y_meter * 1e6

    @property
    def z_micron(self) -> float | None:
        """Current z-coordinate in microns, or None when unspecified."""
        return self.z_meter * 1e6 if self.z_meter is not None else None


# Define a class to represent a StageMark
class StageMark:
    """
    Represents a stage mark with coordinates and an optional conversion to zero-based indexing and meters.
    Attributes:
        index (int): The index of the item, adjusted to zero-based indexing if specified.
        x (float): The x-coordinate of the stage mark, optionally converted to meters.
        y (float): The y-coordinate of the stage mark, optionally converted to meters.
        z (float): The z-coordinate of the stage mark, optionally converted to meters.
    Args:
        item_index (int): The original index of the item.
        x (float): The x-coordinate of the stage mark.
        y (float): The y-coordinate of the stage mark.
        z (float): The z-coordinate of the stage mark.
        convert_to_zero_based (bool, optional): Whether to convert the index to zero-based. Defaults to True.
        convert_to_meter (bool, optional): Whether to convert the coordinates to meters. Defaults to True.
    """

    def __init__(self, item_index, x, y, z, convert_to_zero_based=True, convert_to_meter=True):

        self.index = int(item_index) - 1 if convert_to_zero_based else int(item_index)
        if convert_to_meter:
            self.x = float(x) * 1e-6
            self.y = float(y) * 1e-6
            self.z = float(z) * 1e-6
        else:
            self.x = float(x)
            self.y = float(y)
            self.z = float(z)

    def __repr__(self):
        return f"StageMark(ItemIndex={self.index}, X={self.x}, Y={self.y}, Z={self.z})"


# Function to parse the XML file and create a list of StageMark objects
def parse_stage_marks(file_path: str | Path) -> list[StageMark]:
    """
    Parses an XML file to extract StageMark elements and their attributes.

    Args:
        file_path (str | Path): The path to the XML file to be parsed.
                                Can be a string or Path object.

    Returns:
        list[StageMark]: A list of StageMark objects, each representing a StageMark element
              from the XML file. Each object contains the attributes:
              - index (int): The ItemIndex attribute (converted to zero-based).
              - x (float): The X coordinate in meters.
              - y (float): The Y coordinate in meters.
              - z (float): The Z coordinate in meters.

    Raises:
        FileNotFoundError: If the XML file does not exist.
        ET.ParseError: If the XML file is malformed.

    Example File Content:
        <?xml version="1.0" encoding="utf-8"?>
        <StageMarks>
        <StageMark ItemIndex="1" X="30942.246" Y="10873.572" Z="-8000" />
        <StageMark ItemIndex="2" X="40870.512" Y="10207.245" Z="-8000" />
        <StageMark ItemIndex="3" X="47667.044" Y="10107.296" Z="-8000" />
        <StageMark ItemIndex="4" X="56662.453" Y="10540.409" Z="-8000" />
        <StageMark ItemIndex="5" X="31308.725" Y="19635.767" Z="-8000" />
        <StageMark ItemIndex="6" X="39704.441" Y="19402.553" Z="-8000" />
        <StageMark ItemIndex="7" X="48266.737" Y="18802.859" Z="-8000" />
        <StageMark ItemIndex="8" X="56196.024" Y="18869.491" Z="-8000" />
        </StageMarks>
    """
    # Convert to Path object and check if file exists
    xml_path = Path(file_path)
    if not xml_path.exists():
        raise FileNotFoundError(f"XML file not found: {xml_path}")

    # Parse the XML file
    tree = ET.parse(xml_path)
    root = tree.getroot()

    # List to store StageMark objects
    stage_marks = []

    # Iterate over all StageMark elements in the XML
    for stage_mark in root.findall("StageMark"):
        index = stage_mark.get("ItemIndex")
        x = stage_mark.get("X")
        y = stage_mark.get("Y")
        z = stage_mark.get("Z")

        # Create a StageMark object and add it to the list
        stage_marks.append(StageMark(index, x, y, z, convert_to_zero_based=True, convert_to_meter=True))

    return stage_marks


class StageXYPosition:
    """
    Represents a position on a stage with X and Y coordinates.
    This class encapsulates the coordinates of a position on a stage system,
    typically used for microscopy or other precision positioning applications.
    Attributes:
        x (float): The X coordinate position in meters.
        y (float): The Y coordinate position in meters.
    Example:
        >>> position = StagePosition(10.5, 20.3)
        >>> print(position)
        (X: 10.5 m; Y: 20.3 m)
    """

    def __init__(self, x, y):
        self.x = x
        self.y = y

    def __str__(self):
        return f"(X: {self.x} m; Y: {self.y} m)"


@api_operation("Stage position", SimpleStageServiceStub, methods=("get_position",))
async def get_stageXY_position_simple(simple_stage_service: SimpleStageServiceStub) -> StageXYPosition:
    """
    Get the current stage position using the simple stage service.
    Args:
        simple_stage_service (SimpleStageServiceStub): The simple stage service stub
            used to communicate with the stage hardware.
    Returns:
        StageXYPosition: An object containing the current X and Y coordinates
            of the stage position.
    Raises:
        Any exceptions that may be raised by the simple_stage_service.get_position() call.
    """
    response = await simple_stage_service.get_position(SimpleStageServiceGetPositionRequest())

    return StageXYPosition(response.x, response.y)


@api_operation("Stage movement", SimpleStageServiceStub, methods=("move_to",))
async def move_to_stageXY_position_simple(
    simple_stage_service: SimpleStageServiceStub, stage_positionXY: StageXYPosition,
    *, tolerance_m: float | None = None, settle_s: float = 0, recoverable=None,
) -> None:
    """
    Move the stage to a specified XY position using the simple stage service.

    Args:
        simple_stage_service (SimpleStageServiceStub): The gRPC service stub for controlling the simple stage.
        stage_positionXY (StageXYPosition): The target position containing x and y coordinates to move to.

    Returns:
        None

    Raises:
        grpc.RpcError: If the gRPC call fails or the stage movement encounters an error.
    """
    if tolerance_m is None:
        if settle_s != 0 or recoverable is not None:
            raise ValueError("settle_s/recoverable require an explicit tolerance_m")
        await simple_stage_service.move_to(SimpleStageServiceMoveToRequest(stage_positionXY.x, stage_positionXY.y))
        return
    from math import hypot
    from ._motion import verified_move
    from .validation import finite
    finite(stage_positionXY.x, 'x_m')
    finite(stage_positionXY.y, 'y_m')

    async def distance() -> float:
        actual = await get_stageXY_position_simple(simple_stage_service)
        return hypot(finite(actual.x, 'actual x_m') - stage_positionXY.x,
                     finite(actual.y, 'actual y_m') - stage_positionXY.y)

    await verified_move(lambda: simple_stage_service.move_to(
        SimpleStageServiceMoveToRequest(stage_positionXY.x, stage_positionXY.y)), distance,
        tolerance_m=tolerance_m, settle_s=settle_s, recoverable=recoverable)


@api_operation("Stage and focus movement", SimpleStageServiceStub, methods=("get_position", "move_to"))
@api_operation("Focus movement", FocusServiceStub, methods=("get_position", "move_to"))
async def move_xyz(channel, metadata, pos_xyz: PosXYZ) -> PosXYZ:
    """
    Asynchronously moves the stage and focus to specified X, Y, and Z positions and retrieves the updated positions.
    Args:
        channel: The gRPC channel used for communication with the services.
        metadata: Metadata for the gRPC requests.
        pos_xyz (PosXYZ): Target coordinates in meters. When Z is None, use
            the current focus position without modifying this object.
    Returns:
        PosXYZ: An object containing the updated X, Y, and Z positions in meters.
    Raises:
        Any exceptions raised by the gRPC services during movement or position retrieval.
    """

    # Create instances of stage and focus services
    stage_service = SimpleStageServiceStub(channel=channel, metadata=metadata)
    focus_service = FocusServiceStub(channel=channel, metadata=metadata)

    target_z = pos_xyz.z_meter
    if target_z is None:
        posZ = await focus_service.get_position(FocusServiceGetPositionRequest())
        target_z = posZ.value

    # Move the stage to the specified X and Y coordinates
    await stage_service.move_to(SimpleStageServiceMoveToRequest(x=pos_xyz.x_meter, y=pos_xyz.y_meter))

    # Move the focus to the specified Z position
    await focus_service.move_to(FocusServiceMoveToRequest(value=target_z))

    # Retrieve the current stage positions in microns
    posXY = await stage_service.get_position(SimpleStageServiceGetPositionRequest())
    posZ = await focus_service.get_position(FocusServiceGetPositionRequest())

    return PosXYZ(x_meter=posXY.x, y_meter=posXY.y, z_meter=posZ.value)


@dataclass(frozen=True)
class MotionSetting:
    """One requested stage setting; readbacks are percentages of maximum."""

    requested_percent: float
    actual_x: float | None = None
    actual_y: float | None = None
    error: str | None = None

    @property
    def satisfied(self) -> bool:
        return (self.error is None and self.actual_x is not None and self.actual_y is not None
                and abs(self.actual_x - self.requested_percent) <= 1e-6
                and abs(self.actual_y - self.requested_percent) <= 1e-6)


@dataclass(frozen=True)
class StageMotionResult:
    """Independent speed/acceleration outcomes; None means not requested."""

    speed: MotionSetting | None
    acceleration: MotionSetting | None

    @property
    def satisfied(self) -> bool:
        return all(setting is None or setting.satisfied for setting in (self.speed, self.acceleration))


class StageMotionError(RuntimeError):
    """A requested setting failed; result records settings already applied."""

    def __init__(self, result: StageMotionResult):
        self.result = result
        super().__init__(f'Stage motion settings not satisfied: {result}')


def acquisition_position_to_stage(position, *, preserve_missing_z: bool = False) -> PosXYZ:
    """Convert a read-only plan Position from micrometers to meter coordinates.

    Requires finite X/Y. Missing Z is an error unless the caller explicitly
    requests preservation of current Z. No coordinate-frame transform occurs.
    """
    from .validation import boolean, finite
    boolean(preserve_missing_z, 'preserve_missing_z')
    x_m = finite(position.x, 'position x_um') * 1e-6
    y_m = finite(position.y, 'position y_um') * 1e-6
    z_m = None if position.z is None and preserve_missing_z else finite(position.z, 'position z_um') * 1e-6
    return PosXYZ(x_m, y_m, z_m)


async def set_stage_motion(service, speed_percent: float | None = None,
                           acceleration_percent: float | None = None, *, allow_partial: bool = False) -> StageMotionResult:
    """Set requested values independently using the current SimpleStageService.

    None leaves a setting unchanged. CD7 gateways may support acceleration but
    reject speed. Known unsupported settings are reported independently; other
    errors propagate. Partial application raises StageMotionError unless the
    caller explicitly accepts it. No defaults reset device settings to 100%.
    """
    from grpclib.const import Status
    from grpclib.exceptions import GRPCError
    from .compatibility import ZenApiCompatibilityError
    from .validation import boolean, finite
    boolean(allow_partial, 'allow_partial')
    for name, value in (('speed', speed_percent), ('acceleration', acceleration_percent)):
        if value is not None:
            finite(value, name, minimum=0, maximum=100)
    outcomes = {}
    causes = []
    for name, value in (('acceleration', acceleration_percent), ('speed', speed_percent)):
        if value is None:
            outcomes[name] = None
            continue
        try:
            with api_capabilities(f'Stage {name}', service, methods=(f'set_{name}', f'get_{name}')):
                from zen_api.hardware import v1 as api
                set_name = f'SimpleStageServiceSet{name.title()}Request'
                get_name = f'SimpleStageServiceGet{name.title()}Request'
                with api_capabilities(f'Stage {name} messages', api, members=(set_name, get_name)):
                    request_type = getattr(api, set_name)
                    read_type = getattr(api, get_name)
                await getattr(service, f'set_{name}')(request_type(**{f'{name}_x': value, f'{name}_y': value}))
                actual = await getattr(service, f'get_{name}')(read_type())
                outcomes[name] = MotionSetting(value, finite(actual.x, f'{name}_x'), finite(actual.y, f'{name}_y'))
        except ZenApiCompatibilityError as error:
            causes.append(error)
            outcomes[name] = MotionSetting(value, error=str(error))
        except GRPCError as error:
            if error.status != Status.FAILED_PRECONDITION or 'not supported' not in str(error).lower():
                raise
            causes.append(error)
            outcomes[name] = MotionSetting(value, error=str(error))
    result = StageMotionResult(outcomes['speed'], outcomes['acceleration'])
    if not result.satisfied and not allow_partial:
        raise StageMotionError(result) from (causes[0] if causes else None)
    return result
