# ruff: noqa: E402 -- imports follow the direct-script path bootstrap.
# Allow running this file directly from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import os
from typing import Literal, cast

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from czitools.metadata_tools import czi_metadata as czimd
from pylibCZIrw import czi as pyczi
from skimage import measure, morphology, segmentation
from skimage.filters import gaussian, median
from skimage.morphology import (
    disk,
)
from tqdm.contrib.itertools import product

# Keep the original public names and positional call conventions.
from python_examples.shared.image_geometry import bbox2stageXY as bbox2stageXY
from python_examples.shared.image_geometry import dimension_size as _dimension_size
from python_examples.shared.image_processing import autoThresholding as autoThresholding
from python_examples.shared.image_processing import (
    subtract_background as subtract_background,
)
from python_examples.shared.paths import DATA_DIR


def show_plot(img1: np.ndarray, img2: np.ndarray) -> None:
    # just for testing purposes

    # show the results
    _, ax = plt.subplots(nrows=1, ncols=2, figsize=(12, 6))
    ax[0].imshow(img1, cmap="gray")
    ax[1].imshow(img2, cmap="gray")
    plt.show()


def execute(
    filepath: str,
    separator: str = ";",
    filter_method: str = "none",
    filter_size: int = 3,
    threshold_method: Literal[
        "global_otsu", "local_otsu", "value_based", "triangle"
    ] = "triangle",
    min_objectsize: int = 1000,
    max_holesize: int = 100,
):
    """Main function that executed the workflow.

    :param filepath: file path of the CZI image
    :type filepath: tsr
    :param separator: sepeartor for the CSV table, defaults to ';'
    :type separator: str, optional
    :param filter_method: smoothing filer, defaults to 'none'
    :type filter_method: str, optional
    :param filter_size: kernel size or radius of filter element, defaults to 3
    :type filter_size: int, optional
    :param threshold_method: threshold method, defaults to 'triangle'
    :type threshold_method: str, optional
    :param min_objectsize: minimum object size, defaults to 1000
    :type min_objectsize: int, optional
    :param max_holesize: maximum object size, defaults to 100
    :type max_holesize: int, optional
    :return: outputs
    :rtype: dict
    """

    print("--------------------------------------------------")
    print("FilePath : ", filepath)
    print(os.getcwd())
    print("File exists : ", os.path.exists(filepath))
    print("--------------------------------------------------")

    # define name for figure to be saved
    filename = os.path.basename(filepath)

    # get the metadata from the czi file
    # get the metadata
    mdata = czimd.CziMetadata(filepath)
    if (
        mdata.image is None
        or mdata.sample is None
        or mdata.scale is None
        or mdata.channelinfo is None
    ):
        raise ValueError("CZI metadata is incomplete")

    image = mdata.image
    sample = mdata.sample
    channel_info = mdata.channelinfo
    size_x = image.SizeX
    size_y = image.SizeY
    if size_x is None or size_y is None:
        raise ValueError("CZI image dimensions are missing")

    scale_x = mdata.scale.X if mdata.scale.X is not None else 1.0
    scale_y = mdata.scale.Y if mdata.scale.Y is not None else 1.0
    scale_z = mdata.scale.Z if mdata.scale.Z is not None else 1.0

    # define columns names for dataframe
    cols = ["S", "T", "Z", "C", "Number"]
    objects = pd.DataFrame(columns=cols)

    # scalefactor to read CZI
    sf = 1.0

    # index for channel - currently only single channel images are supported !
    chindex = 0

    # define maximum object sizes
    max_objectsize = 1000000000

    # check if it makes sense
    if max_holesize > min_objectsize:
        min_objectsize = max_holesize

    # check if dimensions are None (because they do not exist for that image)
    size_z = _dimension_size(image.SizeZ)
    size_t = _dimension_size(image.SizeT)
    size_s = _dimension_size(image.SizeS)

    # to make it more readable extract values from metadata dictionary
    stageX = sample.scene_stageX[0]
    stageY = sample.scene_stageY[0]

    # create the savename
    savename_seg = filename.split(".")[0] + "_seg.czi"

    # initialize empty dataframe
    results = pd.DataFrame()

    # write new CZI
    with pyczi.create_czi(savename_seg, exist_ok=True) as czidoc_w:
        with pyczi.open_czi(filepath) as czidoc_r:
            # main loop over all S- T - Z slices
            for (
                s,
                t,
                z,
            ) in product(range(size_s), range(size_t), range(size_z)):
                values = {"S": s, "T": t, "Z": z, "C": chindex, "Number": 0}

                # read 2D plane in case there are (no) scenes
                if image.SizeS is None:
                    img2d = czidoc_r.read(
                        plane={"T": t, "Z": z, "C": chindex}, zoom=sf
                    )[..., 0]
                else:
                    img2d = czidoc_r.read(
                        plane={"T": t, "Z": z, "C": chindex}, zoom=sf, scene=s
                    )[..., 0]

                # preprocessing - filter the image
                if filter_method == "none" or filter_method == "None":
                    image2d_filtered = img2d
                elif filter_method == "median":
                    image2d_filtered = median(img2d, footprint=disk(filter_size))
                elif filter_method == "gauss":
                    image2d_filtered = gaussian(
                        img2d, sigma=filter_size, mode="reflect"
                    )
                else:
                    raise ValueError(f"Unknown filter method: {filter_method}")

                # threshold image
                mask = autoThresholding(image2d_filtered, method=threshold_method)

                # Remove contiguous holes smaller than the specified size
                mask = morphology.remove_small_holes(
                    mask, area_threshold=max_holesize, connectivity=1
                )

                # remove small objects
                mask = morphology.remove_small_objects(mask, min_size=min_objectsize)

                # clear the border
                mask = segmentation.clear_border(mask, bgval=0)

                # label the objects
                mask = cast(np.ndarray, measure.label(mask))

                # measure region properties
                to_measure = ("label", "area", "centroid", "bbox")

                # measure the specified parameters store in dataframe
                props = pd.DataFrame(
                    measure.regionprops_table(
                        mask, intensity_image=img2d, properties=to_measure
                    )
                ).set_index("label")

                # filter objects by size
                props = props[
                    (props["area"] >= min_objectsize)
                    & (props["area"] <= max_objectsize)
                ]

                # add well information for CZI metadata
                try:
                    props["WellId"] = sample.well_array_names[s]
                    props["Well_ColId"] = sample.well_colID[s]
                    props["Well_RowId"] = sample.well_rowID[s]
                except (IndexError, KeyError) as error:
                    # Output expected ImportErrors.
                    print("Key not found:", error)
                    print("Well Information not found. Using S-Index.")
                    props["WellId"] = s
                    props["Well_ColId"] = s
                    props["Well_RowId"] = s

                # add plane indices
                props["S"] = s
                props["T"] = t
                props["Z"] = z
                props["C"] = chindex

                # count the number of objects
                values["Number"] = props.shape[0]

                # update dataframe containing the number of objects
                objects = pd.concat(
                    [objects, pd.DataFrame(values, index=[0])], ignore_index=True
                )
                results = pd.concat([results, props], ignore_index=True)

                # add new axis for CZI writing and adapt pixel type
                mask = mask.astype("uint8")[..., np.newaxis]

                # write the plane with shape (Y, X, 1) to the new CZI file
                czidoc_w.write(
                    data=mask.astype("uint8"),
                    plane={"T": t, "Z": z, "C": chindex},
                    scene=s,
                )

        czidoc_w.write_metadata(
            document_name=savename_seg,
            channel_names={0: channel_info.names[chindex] + "_seg"},
            scale_x=scale_x * 10**-6,
            scale_y=scale_y * 10**-6,
            scale_z=scale_z * 10**-6,
        )

        # rename columns in pandas datatable
        results.rename(
            columns={
                "bbox-0": "ystart",
                "bbox-1": "xstart",
                "bbox-2": "yend",
                "bbox-3": "xend",
            },
            inplace=True,
        )

        # calculate the bbox width in height in [pixel] and [micron]
        results["bbox_width"] = results["xend"] - results["xstart"]
        results["bbox_height"] = results["yend"] - results["ystart"]
        results["bbox_width_scaled"] = results["bbox_width"] * scale_x
        results["bbox_height_scaled"] = results["bbox_height"] * scale_y

        # calculate the bbox center StageXY
        results["bbox_center_stageX"], results["bbox_center_stageY"] = bbox2stageXY(
            image_stageX=stageX,
            image_stageY=stageY,
            sizeX=size_x,
            sizeY=size_y,
            scale=scale_x,
            xstart=results["xstart"],
            ystart=results["ystart"],
            bbox_width=results["bbox_width"],
            bbox_height=results["bbox_height"],
        )

    # show results
    print(results)
    print("Done.")

    # write the CSV data table
    print("Write to CSV File : ", filename)
    csvfile = os.path.splitext(filename)[0] + "_seg_planetable.csv"
    results.to_csv(csvfile, sep=separator, index=False)

    # set the outputs
    outputs = {}
    outputs["segmented_image"] = savename_seg
    outputs["objects_table"] = csvfile

    return outputs


# test code locally
if __name__ == "__main__":
    filepath = str(DATA_DIR / "OverViewScan.czi")

    execute(
        filepath,
        separator=";",
        filter_method="median",
        filter_size=3,
        threshold_method="triangle",
        min_objectsize=100000,
        max_holesize=1000,
    )
