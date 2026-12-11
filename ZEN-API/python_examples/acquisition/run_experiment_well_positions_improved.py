"""A13: acquire one CZI per planned position, count objects, collect owned files.

Coordinates are parsed offline and validated before connection. Both the local
CZEXP and the ZEN output folder must be accessible from this computer. Loading
uses the installed experiment name; keep that template in sync with the file.
No live CD7 carrier queries or unsupported XML mutations are required.
"""

# ruff: noqa: E402 -- imports follow the direct-script path bootstrap.
# Allow running this file directly from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio
import shutil
from uuid import uuid4

from zen_api.acquisition.v1beta import (
    ExperimentServiceCloneRequest,
    ExperimentServiceExportRequest,
    ExperimentServiceGetImageOutputPathRequest,
    ExperimentServiceStub,
)
from zen_api.lm.acquisition.v1 import (
    Position3D,
    TilesServiceAddPositionsRequest,
    TilesServiceClearRequest,
    TilesServiceStub,
)
from zen_api_utils.experiment import load_experiment, run_experiment, stop_experiment
from zen_api_utils.misc import RpcTimeoutPolicy, open_zen_channel, set_logging
from zen_api_utils.preflight import preflight
from zen_api_utils.stage import acquisition_position_to_stage
from zen_api_utils.validation import integer

from python_examples.experiment_files.extract_experiment_positions import (
    extract_positions,
    print_positions,
)
from python_examples.shared.paths import CONFIG_DIR, DATA_DIR, OUTPUT_DIR, require_file

CONFIG_FILE = CONFIG_DIR / "my_config.ini"
EXPERIMENT_FILE = DATA_DIR / "ZEN_API_Test_CD7_Random_Positions.czexp"
RUN_ACQUISITION = (
    False  # Enable after selecting a matching installed experiment and safe positions.
)
TARGET_FOLDER = OUTPUT_DIR / "wellpositions_improved"
SAVE_CLONED_EXPERIMENT = (
    False  # Read-only export of the configured clone; not XML modification.
)
MAX_OBJECTS_PER_WELL = 100  # Cumulative target across even non-adjacent positions.

logger = set_logging()


def count_czi_objects(
    filepath: Path, *, planes: dict[str, tuple[int, int]] | None = None
) -> int:
    """Count bright objects in one selected XY plane using Otsu thresholding.

    planes uses inclusive, zero-based STCZ ranges, selecting one index per axis.
    Omitted axes default to (0, 0); for example, planes={"C": (1, 1)}
    selects channel 1 at S=0, T=0, Z=0. Multi-plane data is rejected.
    Uses the existing labeling helper: remove objects of at most 10 pixels,
    fill small holes, and exclude border-touching objects. RGB is not supported.
    """
    import numpy as np
    from czitools.read_tools import read_tools
    from skimage.filters import threshold_otsu

    from python_examples.shared.processing_tools import ArrayProcessor

    selected_planes = {"S": (0, 0), "T": (0, 0), "C": (0, 0), "Z": (0, 0)}

    if planes is not None:
        selected_planes.update(planes)

    data, _ = read_tools.read_6darray(
        filepath,
        planes=selected_planes,
        use_dask=False,
        use_xarray=False,
    )
    if not isinstance(data, np.ndarray):
        raise TypeError(
            f"Expected a NumPy image array from {filepath}, got {type(data).__name__}"
        )

    if data.ndim not in (6, 7) or data.shape[:4] != (1, 1, 1, 1):
        raise ValueError(
            f"Expected a single STCZ plane from {filepath}, got shape {data.shape}"
        )
    # Remove only acquisition/sample axes; keep Y and X even for one-pixel images.
    image = data[0, 0, 0, 0]

    if image.ndim == 3 and image.shape[-1] == 1:
        image = image[..., 0]

    if image.ndim != 2:
        raise ValueError(
            f"Expected a grayscale YX plane from {filepath}, got shape {image.shape}"
        )

    # Strict comparison keeps a constant background from becoming foreground.
    mask = image > threshold_otsu(image)
    _, count, _ = ArrayProcessor(mask).label_objects(
        max_size_remove=10, label_rgb=False
    )
    return int(count)


async def save_diagnostic_experiment(
    exp_service: ExperimentServiceStub, experiment_id: str, destination: Path
) -> None:
    """Export the configured clone locally without overwriting an earlier snapshot."""
    exported = await exp_service.export(
        ExperimentServiceExportRequest(experiment_id=experiment_id)
    )
    if not exported.xml.strip():
        raise ValueError(
            f"ZEN returned empty diagnostic experiment XML for {destination}"
        )
    with destination.open("x", encoding="utf-8") as stream:
        stream.write(exported.xml)
    logger.info(f"Saved configured experiment before acquisition: {destination}")


def move_acquired_files(acquired_files: list[Path], destination_folder: Path) -> None:
    """Check all paths before moving any CZI; never sweep unrelated output files."""
    # Preflight the complete batch so a missing file cannot cause a partial move.
    for source in acquired_files:
        if not source.is_file():
            raise FileNotFoundError(
                f"Acquired CZI not found: {source}. No run files have been moved."
            )
        destination = destination_folder / source.name
        if destination.exists():
            raise FileExistsError(
                f"Refusing to overwrite {destination}. No run files have been moved."
            )
    for source in acquired_files:
        destination = destination_folder / source.name
        logger.info(f"Moving acquired CZI: {source} -> {destination}")
        shutil.move(str(source), str(destination))
    logger.info(
        f"Moved {len(acquired_files)} acquired CZI files to: {destination_folder}"
    )


async def main() -> None:
    require_file(EXPERIMENT_FILE)
    integer(MAX_OBJECTS_PER_WELL, "MAX_OBJECTS_PER_WELL", minimum=1)
    positions = extract_positions(EXPERIMENT_FILE)
    # Reject any missing/nonfinite XYZ before load, clone, or tile changes.
    stage_positions = [
        acquisition_position_to_stage(position) for position in positions
    ]
    print_positions(positions, title=EXPERIMENT_FILE.name)
    save_path = None
    run_token = uuid4().hex[:12]
    if RUN_ACQUISITION or SAVE_CLONED_EXPERIMENT:
        save_path = TARGET_FOLDER / f"{EXPERIMENT_FILE.stem}_{run_token}"
        save_path.mkdir(parents=True, exist_ok=False)
    acquired_files = []
    objects_per_well = {}
    async with open_zen_channel(CONFIG_FILE, timeout_policy=RpcTimeoutPolicy()) as (
        channel,
        metadata,
    ):
        experiment = ExperimentServiceStub(channel=channel, metadata=metadata)
        tiles = TilesServiceStub(channel=channel, metadata=metadata)
        await preflight(experiment)
        image_output_folder = None
        if RUN_ACQUISITION:
            output = await experiment.get_image_output_path(
                ExperimentServiceGetImageOutputPathRequest()
            )
            image_output_folder = Path(output.image_output_path)
        original_id = await load_experiment(experiment, EXPERIMENT_FILE.stem)
        clone = await experiment.clone(
            ExperimentServiceCloneRequest(experiment_id=original_id)
        )
        # Reuse this single in-memory clone. Reloading a path would lose its edits.
        for index, (position, stage) in enumerate(
            zip(positions, stage_positions, strict=True), start=1
        ):
            well_id = position.well_id
            if well_id and objects_per_well.get(well_id, 0) >= MAX_OBJECTS_PER_WELL:
                logger.info(
                    f"Skipping P{index:03d}: well {well_id} already reached the object target"
                )
                continue
            await tiles.clear(
                TilesServiceClearRequest(experiment_id=clone.experiment_id)
            )
            # The adapter already converted CZEXP micrometers to finite API meters.
            api_position = Position3D(x=stage.x_meter, y=stage.y_meter, z=stage.z_meter)
            await tiles.add_positions(
                TilesServiceAddPositionsRequest(
                    experiment_id=clone.experiment_id, positions=[api_position]
                )
            )
            if SAVE_CLONED_EXPERIMENT and save_path is not None:
                await save_diagnostic_experiment(
                    experiment,
                    clone.experiment_id,
                    save_path / f"position_{index:04d}.czexp",
                )
            if image_output_folder is None:
                continue  # Configuration/export mode still needs ZEN, but acquires nothing.
            well = well_id or "Unassigned"
            output_name = f"{EXPERIMENT_FILE.stem}_{well}_P{index:03d}_{run_token}"
            if (image_output_folder / f"{output_name}.czi").exists():
                raise FileExistsError(output_name)
            try:
                source = await run_experiment(
                    experiment, clone.experiment_id, output_name=output_name
                )
            except BaseException:
                try:
                    await asyncio.wait_for(
                        stop_experiment(experiment, clone.experiment_id, wait_s=5),
                        timeout=10,
                    )
                except Exception as cleanup_error:
                    logger.warning(f"Owned acquisition stop failed: {cleanup_error}")
                raise
            # Always use the returned path. Do not infer filenames from output_name.
            if (
                source.parent.resolve() != image_output_folder.resolve()
                or source in acquired_files
            ):
                raise ValueError(f"Unexpected/reused ZEN output path: {source}")
            acquired_files.append(source)
            object_count = await asyncio.to_thread(count_czi_objects, source)
            logger.info(
                f"Count: {object_count} | Well {well} | P{index:03d} | {source}"
            )
            if well_id:
                objects_per_well[well_id] = (
                    objects_per_well.get(well_id, 0) + object_count
                )
    # Reached only after all acquisitions/analysis succeed. Failures leave CZIs
    # in ZEN's folder for inspection. No unrelated outputs are collected.
    if save_path is not None:
        move_acquired_files(acquired_files, save_path)


if __name__ == "__main__":
    asyncio.run(main())
