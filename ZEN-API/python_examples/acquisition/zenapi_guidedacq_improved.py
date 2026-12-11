#################################################################
# File        : zenapi_guidedacq_improved.py
# Institution : Carl Zeiss Microscopy GmbH
#
#
# Copyright(c) 2025 Carl Zeiss AG, Germany. All Rights Reserved.
#
# Permission is granted to use, modify and distribute this code,
# as long as this copyright notice remains part of the code.
#################################################################

"""A12: guided acquisition using managed services and named-run Path results.

Requires the original CZI/segmentation dependencies and a running ZEN instance.
ZEN output paths must be accessible on this computer (local or mapped share).
This example uses general APIs; it does not apply CD7 carrier/immersion policy.
"""

from __future__ import annotations

# ruff: noqa: E402 -- imports follow the direct-script path bootstrap.
# Allow running this file directly from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio
import shutil
from typing import TYPE_CHECKING, Literal
from uuid import uuid4

from zen_api.acquisition.v1beta import (
    ExperimentServiceCloneRequest,
    ExperimentServiceGetImageOutputPathRequest,
    ExperimentServiceStub,
)
from zen_api.common.v1 import DoublePoint
from zen_api.lm.acquisition.v1 import (
    TilesServiceAddEllipseTileRegionRequest,
    TilesServiceAddPolygonTileRegionRequest,
    TilesServiceAddRectangleTileRegionRequest,
    TilesServiceClearRequest,
    TilesServiceStub,
)
from zen_api_utils.experiment import (
    load_experiment,
    run_experiment,
    save_experiment,
    stop_experiment,
)
from zen_api_utils.misc import RpcTimeoutPolicy, open_zen_channel
from zen_api_utils.preflight import preflight
from zen_api_utils.tiles_positions import (
    TileRegionEllipse,
    TileRegionPolygon,
    TileRegionRectangle,
)
from zen_api_utils.validation import finite, positive

from python_examples.shared.paths import CONFIG_DIR, DATA_DIR, require_file

if TYPE_CHECKING:
    import pandas as pd

RegionType = Literal["polygon", "rectangle", "ellipse"]
CONFIG_FILE = CONFIG_DIR / "config.ini"
OVERVIEW_FILE = DATA_DIR / "OverViewScan.czi"
OVERVIEW_EXPERIMENT = "00000_Overview_15x8_DAPI_5X"
DETAIL_EXPERIMENT = "ZEN_API_GuidedAcq"
RUN_OVERVIEW = False  # False uses the existing CZI above; True acquires a new one.
REGION_TYPE: RegionType = "polygon"
SHOW_OVERVIEW = False  # Optional ZEN TCP display.
SHOW_SEGMENTATION = True
OPEN_DETAILS = False
SAVE_DETAIL_CLONES = False  # Optional supported RPC save under unique names.


async def run_owned(experiment, experiment_id: str, output_name: str) -> Path:
    """Run an explicit ID; on failure request a bounded stop of that same ID."""
    try:
        return await run_experiment(experiment, experiment_id, output_name=output_name)
    except BaseException:
        try:
            await asyncio.wait_for(
                stop_experiment(experiment, experiment_id, wait_s=5), timeout=10
            )
        except Exception as cleanup_error:
            print("Owned acquisition stop failed:", cleanup_error)
        raise


def validate_region(region) -> None:
    finite(region.zvalue, "region Z [m]")
    if isinstance(region, TileRegionPolygon):
        if not region.polygon or len(region.polygon) < 3:
            raise ValueError("A polygon needs at least three vertices")
        for point in region.polygon:
            finite(point.x, "polygon X [m]")
            finite(point.y, "polygon Y [m]")
    elif isinstance(region, (TileRegionRectangle, TileRegionEllipse)):
        finite(region.center_x, "region X [m]")
        finite(region.center_y, "region Y [m]")
        width, height = (
            (region.width, region.height)
            if isinstance(region, TileRegionRectangle)
            else (region.x_diameter, region.y_diameter)
        )
        positive(width, "region width [m]")
        positive(height, "region height [m]")
    else:
        raise TypeError(f"Unsupported region: {type(region).__name__}")


async def gca_run_detailscan(
    experiment: str,
    exp_service,
    tile_service,
    tileregion,
    output_name: str = "zenapi_detail",
    verbose: bool = False,
) -> Path:
    validate_region(tileregion)  # Reject bad geometry before creating/mutating a clone.
    original_id = await load_experiment(exp_service, experiment)
    clone = await exp_service.clone(
        ExperimentServiceCloneRequest(experiment_id=original_id)
    )
    clone_id = clone.experiment_id
    await tile_service.clear(TilesServiceClearRequest(experiment_id=clone_id))
    if isinstance(tileregion, TileRegionRectangle):
        await tile_service.add_rectangle_tile_region(
            TilesServiceAddRectangleTileRegionRequest(
                experiment_id=clone_id,
                center_x=tileregion.center_x,
                center_y=tileregion.center_y,
                width=tileregion.width,
                height=tileregion.height,
                z=tileregion.zvalue,
            )
        )
    elif isinstance(tileregion, TileRegionPolygon):
        await tile_service.add_polygon_tile_region(
            TilesServiceAddPolygonTileRegionRequest(
                experiment_id=clone_id,
                polygon_points=tileregion.polygon,
                z=tileregion.zvalue,
            )
        )
    else:
        await tile_service.add_ellipse_tile_region(
            TilesServiceAddEllipseTileRegionRequest(
                experiment_id=clone_id,
                center_x=tileregion.center_x,
                center_y=tileregion.center_y,
                width=tileregion.x_diameter,
                height=tileregion.y_diameter,
                z=tileregion.zvalue,
            )
        )
    unique_name = f"{output_name}_{tileregion.id}_{uuid4().hex[:12]}"
    if verbose and not await save_experiment(
        clone, exp_service, expname=unique_name, overwrite=False
    ):
        raise RuntimeError("Saving detail clone failed; acquisition was not started")
    # Do not load by path here: that would discard this clone's new region.
    return await run_owned(exp_service, clone_id, unique_name)


async def gca_run_overviewscan(
    experiment: str, exp_service, output_name: str = "zenapi_overview"
) -> Path:
    original_id = await load_experiment(exp_service, experiment)
    clone = await exp_service.clone(
        ExperimentServiceCloneRequest(experiment_id=original_id)
    )
    return await run_owned(
        exp_service, clone.experiment_id, f"{output_name}_{uuid4().hex[:12]}"
    )


def build_regions(results, z_m: float, region_type: RegionType) -> list:
    """Segmentation geometry is in micrometers; supported tile RPCs use meters."""
    if region_type not in ("polygon", "rectangle", "ellipse"):
        raise ValueError(f"Unknown REGION_TYPE: {region_type!r}")
    regions = []
    for index in range(len(results)):
        row = results.iloc[index]
        if region_type == "polygon":
            xs, ys = row["polygon_scaled"]
            if len(xs) != len(ys):
                raise ValueError("Polygon X/Y arrays must have equal length")
            region = TileRegionPolygon()
            region.polygon = [
                DoublePoint(x=float(x) * 1e-6, y=float(y) * 1e-6)
                for x, y in zip(xs, ys, strict=True)
            ]
        else:
            region = (
                TileRegionRectangle()
                if region_type == "rectangle"
                else TileRegionEllipse()
            )
            region.center_x = float(row["bbox_center_stageX"]) * 1e-6
            region.center_y = float(row["bbox_center_stageY"]) * 1e-6
            width = float(row["bbox_width_scaled"]) * 1e-6
            height = float(row["bbox_height_scaled"]) * 1e-6
            if region_type == "rectangle":
                region.width, region.height = width, height
            else:
                region.x_diameter, region.y_diameter = width, height
        region.id, region.zvalue = index, z_m
        validate_region(region)
        regions.append(region)
    return regions


def show_segmentation(
    savename_seg: Path | str,
    results: pd.DataFrame,
    channel: int = 0,
    export: bool = False,
) -> str | Path | None:
    """
    Displays a 2D image plane from a CZI file and overlays segmentation results.

    Args:
        savename_seg (Path | str): Path to the CZI file to be opened.
        results (pd.DataFrame): DataFrame containing segmentation results with polygon coordinates.
        channel (int, optional): The channel to read from the CZI file. Default is 0.
        export (bool, optional): If True, saves the displayed image as a PNG file. Default is False.

    Returns:
        str | Path | None: The path to the saved PNG file if export is True, otherwise None.
    """
    from matplotlib import pyplot as plt
    from pylibCZIrw import czi as pyczi

    with pyczi.open_czi(str(savename_seg)) as czidoc:
        # read a 2d image plane
        img2d = czidoc.read(plane={"C": channel})

    # show the 2D image plane
    plt.ion()
    fig1, ax = plt.subplots(1, 1, figsize=(12, 8))
    ax.imshow(img2d[..., 0], cmap="inferno", vmin=img2d.min(), vmax=img2d.max())

    for tr_id in range(results.shape[0]):
        # get list with X and Y positions for polygon
        xpos = results["polygon"][tr_id][1]
        ypos = results["polygon"][tr_id][0]

        ax.plot(xpos, ypos, "w--", lw=2, alpha=1.0)

    ax.set_title(str(savename_seg))
    plt.show(block=False)
    plt.pause(0.5)  # Pause for a short period to allow the plot to update

    if export:
        plt.savefig(Path(savename_seg).with_suffix(".png"), dpi=300)
        plt.close(fig1)

        return Path(savename_seg).with_suffix(".png")

    return None


def open_in_zen(path: Path) -> None:
    from zen_api_utils.zen_tcpip import ZenCommands

    from zen_api_utils import zen_tcpip_commands

    ZenCommands(zen_tcpip_commands.add_image(str(path))).execute()


async def main() -> None:
    # Analysis dependencies are needed when running, not merely importing the example.
    from czitools.utils import planetable

    from python_examples.shared.processing_tools import segment_czi

    if REGION_TYPE not in ("polygon", "rectangle", "ellipse"):
        raise ValueError("Choose polygon, rectangle or ellipse")
    if not RUN_OVERVIEW:
        require_file(OVERVIEW_FILE)
    acquired_files = []
    async with open_zen_channel(CONFIG_FILE, timeout_policy=RpcTimeoutPolicy()) as (
        channel,
        metadata,
    ):
        experiment = ExperimentServiceStub(channel=channel, metadata=metadata)
        tiles = TilesServiceStub(channel=channel, metadata=metadata)
        await preflight(experiment)  # General idle check; no live carrier dependency.
        output = await experiment.get_image_output_path(
            ExperimentServiceGetImageOutputPathRequest()
        )
        output_folder = Path(output.image_output_path)
        overview = (
            await gca_run_overviewscan(OVERVIEW_EXPERIMENT, experiment)
            if RUN_OVERVIEW
            else OVERVIEW_FILE
        )
        if SHOW_OVERVIEW:
            open_in_zen(overview)
        table, _ = planetable.get_planetable(
            overview, save_table=False, planes={"time": 0, "channel": 0, "zplane": 0}
        )
        z_m = (
            finite(float(table["Z[micron]"].median()), "median overview Z [um]") * 1e-6
        )
        save_folder = output_folder / f"guided_improved_{uuid4().hex[:12]}"
        save_folder.mkdir(parents=True, exist_ok=False)
        # CPU analysis runs in a thread; all microscope operations remain sequential.
        _, results, _, objects = await asyncio.to_thread(
            segment_czi,
            str(overview),
            str(save_folder),
            chindex=0,
            filter_method="gaussian",
            filter_size=7,
            min_objectsize=100000,
            max_holesize=1000,
            add_polygons=True,
        )
        print("Detected objects:", objects["Number"].values[0])
        copied_overview = save_folder / f"{overview.stem}_OV.czi"
        if copied_overview.exists():
            raise FileExistsError(copied_overview)
        shutil.copy2(overview, copied_overview)
        if SHOW_SEGMENTATION:
            show_segmentation(copied_overview, results, export=True)
        regions = build_regions(
            results, z_m, REGION_TYPE
        )  # Validate ALL before the first detail scan.
        for region in regions:
            path = await gca_run_detailscan(
                DETAIL_EXPERIMENT, experiment, tiles, region, verbose=SAVE_DETAIL_CLONES
            )
            if (
                path.parent.resolve() != output_folder.resolve()
                or path in acquired_files
            ):
                raise ValueError(f"Unexpected/reused output path: {path}")
            acquired_files.append(
                path
            )  # Actual ZEN path, even if its basename changed.
    # Check the complete collection before moving any file. Never sweep a folder.
    for source in acquired_files:
        if not source.is_file():
            raise FileNotFoundError(source)
        if (save_folder / source.name).exists():
            raise FileExistsError(save_folder / source.name)
    for source in acquired_files:
        destination = Path(shutil.move(str(source), str(save_folder / source.name)))
        if OPEN_DETAILS:
            open_in_zen(destination)


if __name__ == "__main__":
    asyncio.run(main())
