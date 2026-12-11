#################################################################
# File        : experiment.py
# Institution : Carl Zeiss Microscopy GmbH
#
#
# Copyright(c) 2025 Carl Zeiss AG, Germany. All Rights Reserved.
#
# Permission is granted to use, modify and distribute this code,
# as long as this copyright notice remains part of the code.
#################################################################


from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

# import the auto-generated python modules
from zen_api_utils.compatibility import api_capabilities, api_operation

with api_capabilities("Experiment control"):
    from zen_api.acquisition.v1beta import (
        ExperimentServiceGetImageOutputPathRequest,
        ExperimentServiceLoadRequest,
        ExperimentServiceRunExperimentRequest,
        ExperimentServiceSaveRequest,
        ExperimentServiceStub,
    )
    from zen_api.lm.acquisition.v1 import (
        ExperimentSwAutofocusServiceGetAutofocusParametersResponse,
        TrackInfo,
        TrackServiceGetTrackInfoResponse,
        ZStackServiceGetZStackInfoResponse,
    )
    from zen_api.lm.hardware.v1 import SampleCarrierServiceGetConfiguredContainersRequest, SampleCarrierServiceStub

from zen_api_utils.misc import set_logging

logger = set_logging()


class ExperimentReference(Protocol):
    experiment_id: str


@dataclass
class Tracks:
    info: list[TrackInfo]
    number: int


def show_zstack_info_LM(zstack_info: ZStackServiceGetZStackInfoResponse) -> None:
    """
    Display the Z-Stack information.
    Args:
        zstack_info (ZStackServiceGetZStackInfoResponse): The Z-Stack information to display.
    Returns:
        None
    """

    logger.info("------------  Z-Stack Information Start  ------------")
    logger.info(f"First Slice: {zstack_info.first_slice*1e6:.3f}")
    logger.info(f"Last Slice: {zstack_info.last_slice*1e6:.3f}")
    logger.info(f"Range: {zstack_info.range*1e6:.3f}")
    logger.info(f"Slices: {zstack_info.num_slices}")
    logger.info(f"Interval: {zstack_info.interval*1e6:.3f}")
    logger.info(f"Center Mode: {zstack_info.is_center_mode}")
    logger.info(f"Offset: {zstack_info.offset}")
    logger.info("------------  Z-Stack Information End  ------------")


def show_swaf_info_LM(
    info: ExperimentSwAutofocusServiceGetAutofocusParametersResponse,
) -> None:
    """
    Display the SWAF information.
    Args:
        info (ExperimentSwAutofocusServiceGetAutofocusParametersResponse): The SWAF information.
    Returns:
        None
    """

    logger.info("------------  SWAF Information Start  ------------")
    logger.info(f"Mode: {info.auto_focus_mode}")
    logger.info(f"Sampling: {info.autofocus_sampling}")
    logger.info(f"Contrast Measure: {info.contrast_measure}")
    logger.info(f"Search Strategy: {info.search_strategy}")
    logger.info(f"Lower Limit: {info.lower_limit*1e6:.3f}")
    logger.info(f"Upper Limit: {info.upper_limit*1e6:.3f}")
    logger.info(f"Offset: {info.offset*1e6:.3f}")
    logger.info(f"Reference Channel: {info.reference_channel_name}")
    logger.info(f"Relative Range Auto: {info.relative_range_is_automatic}")
    logger.info(f"Relative Search Range: {info.relative_search_range*1e6:.3f}")
    logger.info(f"Acquisition ROI: {info.use_acquisition_roi}")
    logger.info("------------  SWAF Information End  ------------")


def show_track_info_LM(info: TrackServiceGetTrackInfoResponse) -> Tracks:
    """
    Log detailed information about tracks and their channels, and return a summary.
    Args:
        info (TrackServiceGetTrackInfoResponse): The response object containing track information.
    Returns:
        Tracks: The track information and the number of tracks.
    Logs:
        Logs the start and end of track information.
        Logs each track's index and activation status.
        Logs each channel's index, name, and activation status within each track.
    """

    tracks = Tracks(info=info.track_info, number=len(info.track_info))

    logger.info("------------  Track Information Start  ------------")

    for index, ti in enumerate(info.track_info):

        for ch in range(len(ti.channels)):
            logger.info(
                f"TR: {index} - {ti.is_activated} CH: {ch} - {ti.channels[ch].name} - {ti.channels[ch].is_activated}"
            )

    logger.info("------------  Track Information End  ------------")

    return tracks


async def save_experiment(
    exp: ExperimentReference,
    expservice: ExperimentServiceStub,
    expname: str = "MyExperiment",
    overwrite: bool = False,
):
    """
    Saves the modified experiment using a defined name.
    Args:
        exp (ExperimentServiceLoadResponse): The experiment to be saved.
        expservice (ExperimentServiceStub): The service stub to handle the save operation.
        expname (str, optional): The name to save the experiment as. Defaults to "MyExperiment".
        overwrite (bool, optional): Whether to allow overwriting an existing experiment with the same name. Defaults to False.
    Returns:
        bool: True if the experiment was saved successfully, False otherwise.
    Raises:
        Exception: If there is an error during the save operation, it will be logged and the function will return False.
    """
    try:
        # save the modified experiment using a defined name without the *.czexp extension
        logger.info("Saving Experiment ...")
        with api_capabilities("Experiment saving", expservice, methods=("save",)):
            await expservice.save(
                ExperimentServiceSaveRequest(
                    experiment_id=exp.experiment_id,
                    experiment_name=expname,
                    allow_override=overwrite,
                )
            )

        return True

    except Exception as e:
        logger.error(f"Error saving experiment: {e}")

        return False


def delete_czifile(image_folder: str | Path, cziname: str) -> bool:
    """
    Deletes a CZI file from the specified folder.

    Args:
        image_folder (str | Path): The path to the folder containing the CZI file.
        cziname (str): The name of the CZI file (without the .czi extension).

    Returns:
        bool: True if the file was successfully deleted, False otherwise.

    Raises:
        ValueError: If image_folder or cziname is empty or None.
    """

    # Input validation
    if not image_folder:
        logger.error("Image folder path cannot be empty or None")
        return False

    if not cziname or not cziname.strip():
        logger.error("CZI filename cannot be empty or None")
        return False

    try:
        # Convert to Path object and validate
        folder_path = Path(image_folder)

        # For string inputs, check if empty after stripping
        if isinstance(image_folder, str) and not image_folder.strip():
            logger.error("Image folder path cannot be empty")
            return False

        # Clean the filename - remove .czi extension if already present
        clean_filename = cziname.strip()
        if clean_filename.lower().endswith(".czi"):
            clean_filename = clean_filename[:-4]

        filepath2check = folder_path / f"{clean_filename}.czi"

        # Check if the path is valid and file exists
        if not filepath2check.parent.exists():
            logger.error(f"Directory does not exist: {filepath2check.parent}")
            return False

        if filepath2check.exists():
            # Check if it's actually a file (not a directory)
            if not filepath2check.is_file():
                logger.error(f"Path exists but is not a file: {filepath2check}")
                return False

            logger.info(f"Deleting CZI file: {filepath2check}")
            filepath2check.unlink()

            # Verify deletion was successful
            if filepath2check.exists():
                logger.error(f"Failed to delete file: {filepath2check}")
                return False

            logger.info(f"Successfully deleted: {filepath2check}")
            return True
        else:
            logger.warning(f"File does not exist: {filepath2check}")
            return False

    except PermissionError as e:
        logger.error(f"Permission denied when trying to delete {filepath2check}: {e}")
        return False
    except OSError as e:
        logger.error(f"OS error when trying to delete {filepath2check}: {e}")
        return False
    except Exception as e:
        logger.error(f"Unexpected error when trying to delete CZI file: {e}")
        return False


@api_operation("Experiment loading", ExperimentServiceStub, methods=("load",))
async def load_experiment(experiment_service: ExperimentServiceStub, experiment_name: str) -> str:
    """
    Load an experiment by name and return its ID.
    Args:
        experiment_service (ExperimentServiceStub): The experiment service stub for making API calls.
        experiment_name (str): The name of the experiment to load.
    Returns:
        str: The unique identifier of the loaded experiment.
    Raises:
        Exception: If the experiment loading fails or the experiment is not found.
    """
    response = await experiment_service.load(ExperimentServiceLoadRequest(experiment_name))

    return response.experiment_id


@api_operation("Experiment execution", ExperimentServiceStub, methods=("get_image_output_path", "run_experiment"))
async def run_experiment(experiment_service: ExperimentServiceStub, experiment_id: str, *, output_name: str | None = None) -> Path:
    """
    Run an experiment and return the path to the output image file.
    This function initiates an experiment execution by first retrieving the image output path
    from the experiment service, then running the specified experiment, and finally constructing
    the full path to the resulting CZI image file.
    Args:
        experiment_service (ExperimentServiceStub): The gRPC service stub for experiment operations.
        experiment_id (str): The unique identifier of the experiment to run.
    Returns:
        Path: The complete file path to the generated CZI image file, constructed by combining
              the image output path with the experiment's output name and .czi extension.
    Raises:
        Exception: May raise exceptions from the underlying gRPC service calls if the experiment
                   service is unavailable or if the experiment execution fails.
    """
    response = await experiment_service.get_image_output_path(ExperimentServiceGetImageOutputPathRequest())
    image_output_path = response.image_output_path

    request = ExperimentServiceRunExperimentRequest(experiment_id)
    if output_name is not None:
        request.output_name = _czi_basename(output_name)
    response = await experiment_service.run_experiment(request)

    return Path(image_output_path) / f"{response.output_name}.czi"


@api_operation("Sample carrier configuration", SampleCarrierServiceStub, methods=("get_configured_containers",))
async def get_configured_containernames(
    sample_carrier_service: SampleCarrierServiceStub, experiment_id: str
) -> list[str]:
    """
    Retrieve a list of configured containers for a specific experiment.

    Args:
        sample_carrier_service (SampleCarrierServiceStub): The gRPC service stub for sample carrier operations.
        experiment_id (str): The unique identifier of the experiment to get configured containers for.

    Returns:
        List[str]: A list of names of the configured containers associated with the specified experiment.

    Raises:
        grpc.RpcError: If the gRPC call fails or the experiment ID is not found.
    """
    configured_containers = await sample_carrier_service.get_configured_containers(
        SampleCarrierServiceGetConfiguredContainersRequest(experiment_id=experiment_id)
    )

    container_names = [container.container_name for container in configured_containers.configured_containers]

    return container_names


@dataclass(frozen=True)
class ExperimentResult:
    """An owned run; server paths are independent of client filesystem paths."""

    experiment_id: str
    server_image_path: str
    local_image_path: Path | None = None


@dataclass(frozen=True)
class ExperimentStatus:
    """Status of a queried run; image/scene indices retain the gateway convention."""

    is_experiment_running: bool
    is_acquisition_running: bool
    images_acquired_index: int
    images_count: int
    scenes_index: int
    scenes_count: int

    @property
    def busy(self) -> bool:
        return self.is_experiment_running or self.is_acquisition_running


def _czi_basename(name: str) -> str:
    import re
    if not isinstance(name, str):
        raise ValueError('output_name must be a basename')
    name = name[:-4] if name.lower().endswith('.czi') else name
    if (not name or name in {'.', '..'} or name[-1:] in {' ', '.'}
            or re.search(r'[<>:"/\\|?*\x00-\x1f]', name)
            or name.split('.')[0].upper() in {'CON', 'PRN', 'AUX', 'NUL',
                                              *(f'COM{i}' for i in range(1, 10)), *(f'LPT{i}' for i in range(1, 10))}):
        raise ValueError('output_name must be a valid Windows file basename')
    return name


async def load_experiment_from_path(service, server_path: str | Path) -> str:
    """Load a path on the ZEN host, removing only a terminal .czexp suffix.

    No client Path.exists check is made: remote Windows files need not be
    mounted on the Python client. Use a distinct experiment name for edited
    files to avoid server-side caching on affected ZEN versions.
    """
    value = str(server_path)
    if not value.strip():
        raise ValueError('server_path must not be empty')
    return await load_experiment(service, value[:-6] if value.lower().endswith('.czexp') else value)


async def get_running_experiment_status(service, experiment_id: str | None = None) -> ExperimentStatus | None:
    """Read status without motion; None means idle only for the active query.

    The verified active-query idle signal is FAILED_PRECONDITION. With an
    explicit ID that status is propagated rather than reclassified as idle.
    """
    from grpclib.const import Status
    from grpclib.exceptions import GRPCError
    with api_capabilities('Experiment status', service, methods=('get_status',)):
        from zen_api.acquisition.v1beta import ExperimentServiceGetStatusRequest
        try:
            response = await service.get_status(ExperimentServiceGetStatusRequest(experiment_id=experiment_id or ''))
        except GRPCError as error:
            if experiment_id is None and error.status == Status.FAILED_PRECONDITION:
                return None
            raise
    status = response.status
    return ExperimentStatus(status.is_experiment_running, status.is_acquisition_running,
                            status.images_acquired_index, status.images_count, status.scenes_index, status.scenes_count)


async def is_microscope_busy(service) -> bool:
    """Read active acquisition state; query errors never count as idle."""
    status = await get_running_experiment_status(service)
    return status is not None and status.busy


async def stop_experiment(service, experiment_id: str, *, wait_s: float | None = None, poll_s: float = .25) -> None:
    """Stop an explicitly owned experiment, optionally confirming completion.

    Requires a nonempty ID. Acceptance alone is not completion. No empty-ID
    fallback, hardware motion, implicit retry or process-global state is used.
    """
    import asyncio
    from .validation import positive
    if not isinstance(experiment_id, str) or not experiment_id.strip():
        raise ValueError('stop_experiment requires an explicit experiment_id')
    positive(poll_s, 'poll_s')
    if wait_s is not None:
        positive(wait_s, 'wait_s')
    with api_capabilities('Stop owned experiment', service, methods=('stop',)):
        from zen_api.acquisition.v1beta import ExperimentServiceStopRequest
        await service.stop(ExperimentServiceStopRequest(experiment_id=experiment_id))
    if wait_s is not None:
        async with asyncio.timeout(wait_s):
            while True:
                status = await get_running_experiment_status(service, experiment_id)
                if not status.busy:
                    return
                await asyncio.sleep(poll_s)


def _server_image_path(folder: str, basename: str) -> str:
    from pathlib import PureWindowsPath, PurePosixPath
    path_type = PureWindowsPath if ('\\' in folder or PureWindowsPath(folder).drive) else PurePosixPath
    return str(path_type(folder) / f'{basename}.czi')


def _collect_owned_file(source: Path, target: Path, *, remove_source: bool) -> Path:
    """Copy without overwrite, verify digest, then optionally remove owned source."""
    import hashlib
    import os
    if not source.is_file():
        raise FileNotFoundError(f'Acquired CZI is unavailable on the client: {source}')
    if source.resolve() == target.resolve():
        return source
    target.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation protects against other writers, including another run
    # racing with the preflight check. Never remove a target we did not create.
    with target.open('xb') as output:
        try:
            source_hash = hashlib.sha256()
            with source.open('rb') as incoming:
                for chunk in iter(lambda: incoming.read(1024 * 1024), b''):
                    source_hash.update(chunk)
                    output.write(chunk)
            output.flush()
            os.fsync(output.fileno())
        except BaseException:
            output.close()
            target.unlink()
            raise
    try:
        with target.open('rb') as incoming:
            copied_hash = hashlib.file_digest(incoming, 'sha256')
        if source_hash.digest() != copied_hash.digest():
            raise OSError('Acquired file checksum mismatch after collection')
    except BaseException:
        target.unlink()
        raise
    if remove_source:
        source.unlink()
    return target


async def run_experiment_from_path(
    service, server_path: str | Path, *, output_name: str | None = None,
    destination: str | Path | None = None, server_path_resolver=None, remove_source: bool = False,
    on_loaded=None,
) -> ExperimentResult:
    """Load/run one CZI acquisition and optionally collect its owned output.

    Requires export metadata to reject known split-scene output before running.
    A unique suffix establishes ownership even with a supplied output prefix.
    Local collection requires an explicit server-path-to-client-path resolver.
    Unrelated files are never deleted. Without a resolver only the server path
    is returned; its existence is not claimed to have been verified locally.
    ``on_loaded(id)`` lets the caller record ownership before execution, so a
    failure/cancellation handler can stop that explicit ID.
    """
    import uuid
    from .experiment_acquisition import query_experiment_acquisition
    from .validation import boolean
    boolean(remove_source, 'remove_source')
    for callback, name in ((server_path_resolver, 'server_path_resolver'), (on_loaded, 'on_loaded')):
        if callback is not None and not callable(callback):
            raise ValueError(f'{name} must be callable')
    if destination is not None and server_path_resolver is None:
        raise ValueError('Collection requires an explicit server_path_resolver')
    if remove_source and destination is None:
        raise ValueError('remove_source requires a collection destination')
    prefix = _czi_basename(output_name) if output_name is not None else 'zenapi'
    basename = f'{prefix}_{uuid.uuid4().hex}'
    target = Path(destination) / f'{basename}.czi' if destination is not None else None
    if target is not None and target.exists():
        raise FileExistsError(target)
    experiment_id = await load_experiment_from_path(service, server_path)
    if on_loaded is not None:
        on_loaded(experiment_id)
    acquisition = await query_experiment_acquisition(service, experiment_id)
    if acquisition.split_scenes_in_separate_files:
        raise ValueError('Single-CZI collection does not support split-scene output')
    with api_capabilities('Experiment execution', service, methods=('get_image_output_path', 'run_experiment')):
        folder = await service.get_image_output_path(ExperimentServiceGetImageOutputPathRequest())
        server_image_path = _server_image_path(folder.image_output_path, basename)
        local = Path(server_path_resolver(server_image_path)) if server_path_resolver else None
        if local is not None and local.exists():
            raise FileExistsError(f'Acquisition output already exists: {local}')
        result = await service.run_experiment(ExperimentServiceRunExperimentRequest(experiment_id=experiment_id, output_name=basename))
    if _czi_basename(result.output_name) != basename:
        raise RuntimeError('ZEN returned an unexpected output name; result ownership is uncertain')
    if local is not None:
        if not local.is_file():
            raise FileNotFoundError(f'Expected acquired CZI is unavailable: {local}')
        if target is not None:
            local = _collect_owned_file(local, target, remove_source=remove_source)
    return ExperimentResult(experiment_id, server_image_path, local)
