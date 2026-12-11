#################################################################
# Copyright(c) 2025 Carl Zeiss AG, Germany. All Rights Reserved.
#
# Permission is granted to use, modify and distribute this code,
# as long as this copyright notice remains part of the code.
#################################################################

"""Image-to-stage geometry shared by the analysis examples; stage units are micrometers."""

from typing import Any

import numpy as np


def dimension_size(value: int | None) -> int:
    return value if value is not None else 1


def bbox2stageXY(
    image_stageX: float = 0,
    image_stageY: float = 0,
    sizeX: int = 10,
    sizeY: int = 20,
    scale: float = 1.0,
    xstart: Any = 20,
    ystart: Any = 30,
    bbox_width: Any = 5,
    bbox_height: Any = 5,
) -> tuple[Any, Any]:
    """Calculate the center of the bounding box as StageXY coordinate [micron]

    :param image_stageX: image center stageX [micron], defaults to 0
    :type image_stageX: int, optional
    :param image_stageY: image center stageY [micron], defaults to 0
    :type image_stageY: int, optional
    :param sizeX: number of pixel in X, defaults to 10
    :type sizeX: int, optional
    :param sizeY: number of pixel in Y, defaults to 20
    :type sizeY: int, optional
    :param scale: scaleXY [micron], defaults to 1.0
    :type scale: float, optional
    :param xstart: xstart of the bbox [pixel], defaults to 20
    :type xstart: int, optional
    :param ystart: ystart of the bbox [pixel], defaults to 30
    :type ystart: int, optional
    :param bbox_width: width of the bbox [pixel], defaults to 5
    :type bbox_width: int, optional
    :param bbox_height: height of the bbox [pixel], defaults to 5
    :type bbox_height: int, optional
    :return: bbox_center_stageX, bbox_center_stageY [micron]
    :rtype: float
    """

    # calculate the width and height of the image in [micron]
    width = sizeX * scale
    height = sizeY * scale

    # get the origin (top-right) of the image [micron]
    X0_stageX = image_stageX - width / 2
    Y0_stageY = image_stageY - height / 2

    # calculate the coordinates of the bounding box as stage coordinates
    bbox_center_stageX = X0_stageX + (xstart + bbox_width / 2) * scale
    bbox_center_stageY = Y0_stageY + (ystart + bbox_height / 2) * scale

    return bbox_center_stageX, bbox_center_stageY


def xy2stageXY(
    *,
    image_stageX: float = 0,
    image_stageY: float = 0,
    sizeX: int = 10,
    sizeY: int = 20,
    scale: float = 1.0,
    x: float | list[float] | None = None,
    y: float | list[float] | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    # Preserve the historical default coordinates without mutable defaults.
    if x is None:
        x = [20.0]
    elif not isinstance(x, list):
        x = [x]

    if y is None:
        y = [30.0]
    elif not isinstance(y, list):
        y = [y]

    # calculate the width and height of the image in [micron]
    width = sizeX * scale
    height = sizeY * scale

    # get the origin (top-right) of the image [micron]
    X0_stageX = image_stageX - width / 2
    Y0_stageY = image_stageY - height / 2

    # calculate the coordinates of the bounding box as stage coordinates
    x_stageX = X0_stageX + np.asarray(x) * scale
    y_stageY = Y0_stageY + np.asarray(y) * scale

    return x_stageX, y_stageY
