#################################################################
# Copyright(c) 2025 Carl Zeiss AG, Germany. All Rights Reserved.
#
# Permission is granted to use, modify and distribute this code,
# as long as this copyright notice remains part of the code.
#################################################################

"""Shared threshold and morphological background mechanics, retaining legacy comparisons."""

from typing import Literal

import numpy as np
from skimage.filters import rank, threshold_otsu, threshold_triangle
from skimage.morphology import ball, black_tophat, disk, white_tophat


def subtract_background(
    image: np.ndarray,
    elem: Literal["disk", "ball"] = "disk",
    radius: int = 50,
    light_bg: bool = False,
) -> np.ndarray:
    """Background subtraction using structure element.
    Slightly adapted from: https://forum.image.sc/t/background-subtraction-in-scikit-image/39118/4

    :param image: input image
    :type image: NumPy.Array
    :param elem: type of the structure element, defaults to 'disk'
    :type elem: str, optional
    :param radius: size of structure element [pixel], defaults to 50
    :type radius: int, optional
    :param light_bg: light background, defaults to False
    :type light_bg: bool, optional
    :return: image with background subtracted
    :rtype: NumPy.Array
    """
    # use 'ball' here to get a slightly smoother result at the cost of increased computing time
    if elem == "disk":
        str_el = disk(radius)
    else:
        str_el = ball(radius)

    if light_bg:
        img_subtracted = black_tophat(image, str_el)
    else:
        img_subtracted = white_tophat(image, str_el)

    return np.asarray(img_subtracted)


def autoThresholding(
    image2d: np.ndarray,
    method: Literal[
        "global_otsu", "local_otsu", "value_based", "triangle"
    ] = "triangle",
    radius: int = 10,
    value: int = 50,
) -> np.ndarray:
    """Autothreshold an 2D intensity image which is calculated using:
    binary = image2d >= thresh

    :param image2d: input image for thresholding
    :type image2d: NumPy.Array
    :param method: choice of thresholding method, defaults to 'triangle'
    :type method: str, optional
    :param radius: radius of disk when using local Otsu threshold, defaults to 10
    :type radius: int, optional
    :param value: manual threshold value, defaults to 50
    :type value: int, optional
    :return: binary - binary mask from thresholding
    :rtype: NumPy.Array
    """

    # calculate global Otsu threshold
    if method == "global_otsu":
        thresh = threshold_otsu(image2d)

    # calculate local Otsu threshold
    elif method == "local_otsu":
        thresh = rank.otsu(image2d, disk(radius))

    elif method == "value_based":
        thresh = value

    else:
        thresh = threshold_triangle(image2d)

    binary = image2d >= thresh

    return binary
