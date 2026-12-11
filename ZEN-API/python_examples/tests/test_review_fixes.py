"""Offline regressions for approved R01–R08, using fake services/streams only."""

import asyncio
import builtins
import importlib.util
import json
import os
import subprocess
import sys
from contextlib import asynccontextmanager
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock

import pytest

from python_examples.shared import control, paths, stream_startup


def load(relative):
    file = paths.EXAMPLES_DIR / relative
    spec = importlib.util.spec_from_file_location("review_test_" + file.stem, file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def connection(module, monkeypatch):
    events = []

    @asynccontextmanager
    async def open_channel(*args, **kwargs):
        events.append("open")
        try:
            yield object(), []
        finally:
            events.append("closed")

    monkeypatch.setattr(module, "open_zen_channel", open_channel)
    return events


def test_data_override_and_missing_guidance(tmp_path):
    env = os.environ.copy()
    env["ZEN_API_EXAMPLES_DATA_DIR"] = "external-test-data"
    env["PYTHONPATH"] = str(paths.EXAMPLES_DIR.parent)
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import json; from python_examples.shared.paths import DATA_DIR; print(json.dumps(str(DATA_DIR)))",
        ],
        cwd=tmp_path,
        env=env,
        text=True,
        capture_output=True,
        timeout=10,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == str(paths.EXAMPLES_DIR / "external-test-data")
    with pytest.raises(FileNotFoundError, match="ZEN_API_EXAMPLES_DATA_DIR"):
        paths.require_file(tmp_path / "missing.czi")


def test_default_data_directory_uses_bundled_assets_from_any_cwd(tmp_path):
    env = os.environ.copy()
    env.pop("ZEN_API_EXAMPLES_DATA_DIR", None)
    env["PYTHONPATH"] = str(paths.EXAMPLES_DIR.parent)
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "from python_examples.shared.paths import DATA_DIR, require_file; "
            "print(require_file(DATA_DIR / 'OverViewScan.czi'))",
        ],
        cwd=tmp_path,
        env=env,
        text=True,
        capture_output=True,
        timeout=10,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == str(paths.CONFIG_DIR / "data" / "OverViewScan.czi")


def test_missing_input_fails_before_connecting(monkeypatch, tmp_path):
    module = load("hardware/zenapi_stage_LM_stagemarks.py")
    module.stagemarks_path = tmp_path / "missing.czstm"
    events = connection(module, monkeypatch)
    with pytest.raises(FileNotFoundError, match="ZEN_API_EXAMPLES_DATA_DIR"):
        asyncio.run(module.main([]))
    assert events == []


def test_changer_summary_accepts_nonempty_diagnostic_lists():
    module = load("hardware/zenapi_changers.py")
    result = dict(
        objective={"status": "success"},
        optovar=None,
        reflector={"status": "error"},
        filterwheel=None,
        skipped=["optovar"],
        warnings=["settling"],
        errors=["reflector"],
    )
    assert module.successful_changers(result) == ["objective"]


@pytest.mark.parametrize("failure", ["observation", "start", "cancel", None])
def test_status_failure_never_opens_czi_and_closes_channel(
    failure, monkeypatch, tmp_path
):
    module = load("acquisition/zenapi_experiment_status.py")
    events = connection(module, monkeypatch)
    module.open_czi = failure is not None
    seen = []

    async def statuses(request):
        if failure == "observation":
            raise RuntimeError("observation failed")
        if failure == "cancel":
            raise asyncio.CancelledError()
        # False experiment flag alone must not permit opening the result.
        for acquisition_running in (True, False):
            seen.append(acquisition_running)
            yield NS(
                status=NS(
                    is_experiment_running=False,
                    is_acquisition_running=acquisition_running,
                    scenes_index=0,
                    tiles_index=0,
                    time_points_index=0,
                    channels_index=0,
                    zstack_slices_index=0,
                    images_acquired_index=0,
                )
            )

    service = NS(
        load=AsyncMock(return_value=NS(experiment_id="owned-id")),
        get_image_output_path=AsyncMock(
            return_value=NS(image_output_path=str(tmp_path))
        ),
        start_experiment=AsyncMock(
            return_value=NS(output_name="actual"),
            side_effect=RuntimeError("start uncertain") if failure == "start" else None,
        ),
        register_on_status_changed=statuses,
    )
    monkeypatch.setattr(module, "ExperimentServiceStub", Mock(return_value=service))
    stop = AsyncMock()
    monkeypatch.setattr(module, "stop_experiment", stop)
    opened = Mock(side_effect=AssertionError("must not open an unconfirmed CZI"))
    monkeypatch.setattr(module.pyczi, "open_czi", opened)
    if failure:
        with pytest.raises(
            asyncio.CancelledError if failure == "cancel" else RuntimeError
        ):
            asyncio.run(module.main([]))
        assert stop.await_args.args[1] == "owned-id"
    else:
        asyncio.run(module.main([]))
        assert seen == [True, False]
        stop.assert_not_called()
    opened.assert_not_called()
    assert events == ["open", "closed"]


@pytest.mark.parametrize("polling", [False, True])
def test_receiver_sends_request_before_acquisition_and_retains_first_frame(polling):
    from zen_api.acquisition import v1beta as api

    if polling and not hasattr(
        api, "ExperimentStreamingServiceGetNextFrameAllExperimentsRequest"
    ):
        pytest.skip("GetNextFrame polling was added in generated API 2026.11.1")

    async def scenario():
        events = []
        acquisition = asyncio.Event()
        frame = object()

        class Stream:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                events.append("stream closed")

            async def send_message(self, request, **kwargs):
                events.append("request sent")

            async def recv_message(self):
                await acquisition.wait()
                return frame

            def __aiter__(self):
                return self

            async def __anext__(self):
                return await self.recv_message()

        channel = NS(request=Mock(return_value=Stream()))
        ready = asyncio.Event()
        request = (
            api.ExperimentStreamingServiceGetNextFrameAllExperimentsRequest()
            if polling
            else api.ExperimentStreamingServiceMonitorAllExperimentsRequest()
        )

        async def receive():
            from contextlib import aclosing

            async with aclosing(
                stream_startup.receive_frames(
                    channel, [], request, ready, polling=polling
                )
            ) as frames:
                async for received in frames:
                    assert received is frame
                    events.append("first frame")
                    break

        async def start():
            assert events == ["request sent"]
            events.append("start")
            acquisition.set()

        await stream_startup.receive_then_start(receive(), ready, start)
        assert events == ["request sent", "start", "first frame", "stream closed"]
        assert not [t for t in asyncio.all_tasks() if t is not asyncio.current_task()]

    asyncio.run(scenario())


@pytest.mark.parametrize("reason", ["timeout", "receiver", "startup", "cancel"])
def test_startup_failure_cancels_and_drains_owned_tasks(reason):
    async def scenario():
        ready = asyncio.Event()
        stopped = []

        async def receiver():
            try:
                if reason == "receiver":
                    raise RuntimeError("receiver failed")
                if reason != "timeout":
                    ready.set()
                await asyncio.Event().wait()
            finally:
                stopped.append(True)

        start = AsyncMock(
            side_effect=asyncio.CancelledError()
            if reason == "cancel"
            else RuntimeError("start failed")
        )
        expected = (
            TimeoutError
            if reason == "timeout"
            else asyncio.CancelledError
            if reason == "cancel"
            else RuntimeError
        )
        with pytest.raises(expected):
            await stream_startup.receive_then_start(
                receiver(), ready, start, timeout_s=0.01
            )
        if reason in ("timeout", "receiver"):
            start.assert_not_called()
        assert stopped
        assert not [t for t in asyncio.all_tasks() if t is not asyncio.current_task()]

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "file",
    [
        "experiment_files/use_czexp_extractor.py",
        "image_analysis/segment_image.py",
        "image_analysis/segment_objects_scale.py",
    ],
)
def test_offline_import_does_not_process_write_or_show(file, monkeypatch, tmp_path):
    from python_examples.shared import processing_tools
    from zen_api_utils import extract_czexp_plan

    fail = Mock(side_effect=AssertionError("import performed processing"))
    monkeypatch.setattr(processing_tools, "segment_czi", fail)
    monkeypatch.setattr(extract_czexp_plan, "extract_plan", fail)
    monkeypatch.chdir(tmp_path)
    module = load(file)
    assert callable(module.main)
    fail.assert_not_called()
    assert not list(tmp_path.iterdir())


def test_viewer_import_needs_no_model_packages(monkeypatch):
    original = builtins.__import__

    def restricted(name, *args, **kwargs):
        if name.split(".")[0] in ("torch", "czmodel", "onnxruntime"):
            raise AssertionError("model package imported for basic viewing: " + name)
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", restricted)
    module = load("streaming/zenapi_streaming.py")
    assert module.pg.Qt.QT_LIB.lower() == os.environ["QT_API"]
    assert module.Processing.NO_PROCESSING


def test_historical_initialization_import_is_safe_and_capability_error_is_clear():
    from zen_api_utils.compatibility import ZenApiCompatibilityError

    module = load("hardware/zenapi_mic_initialization.py")
    with pytest.raises(
        ZenApiCompatibilityError, match="zenapi_mic_initialization_improved"
    ):
        asyncio.run(module.main([]))


def test_short_script_closes_on_service_failure(monkeypatch):
    module = load("hardware/zenapi_camera_LM.py")
    events = connection(module, monkeypatch)
    monkeypatch.setattr(module, "CameraServiceStub", Mock(return_value=object()))
    monkeypatch.setattr(
        module,
        "get_cameras_info_LM",
        AsyncMock(side_effect=RuntimeError("read failed")),
    )
    with pytest.raises(RuntimeError, match="read failed"):
        asyncio.run(module.main([]))
    assert events == ["open", "closed"]


def test_save_failure_and_output_collision_are_explicit(monkeypatch, tmp_path):
    monkeypatch.setattr(control, "save_experiment", AsyncMock(return_value=False))
    with pytest.raises(RuntimeError, match="could not save"):
        asyncio.run(
            control.save_experiment_checked(
                NS(experiment_id="clone"), object(), "example"
            )
        )
    prior = tmp_path / "previous.czi"
    prior.write_bytes(b"earlier acquisition")
    with pytest.raises(FileExistsError):
        control.require_new_output(tmp_path, "previous")
    assert prior.read_bytes() == b"earlier acquisition"


def test_job_failure_cancels_status_observer():
    async def scenario():
        closed = []

        async def observe():
            try:
                await asyncio.Event().wait()
            finally:
                closed.append(True)

        async def fail():
            await asyncio.sleep(0)
            raise RuntimeError("job failed")

        with pytest.raises(RuntimeError, match="job failed"):
            await control.run_with_status(fail(), observe())
        assert closed
        assert not [t for t in asyncio.all_tasks() if t is not asyncio.current_task()]

    asyncio.run(scenario())


def test_zstack_uses_server_output_folder_and_refuses_collision_before_motion(
    monkeypatch, tmp_path
):
    module = load("acquisition/zenapi_zstack.py")
    events = connection(module, monkeypatch)
    original = tmp_path / (module.czi_name_mod2 + ".czi")
    original.write_bytes(b"existing acquisition")
    service = NS(
        get_image_output_path=AsyncMock(
            return_value=NS(image_output_path=str(tmp_path))
        )
    )
    monkeypatch.setattr(module, "ExperimentServiceStub", Mock(return_value=service))
    focus = Mock()
    monkeypatch.setattr(module, "FocusServiceStub", focus)
    with pytest.raises(FileExistsError):
        asyncio.run(module.main([]))
    focus.assert_not_called()
    assert original.read_bytes() == b"existing acquisition"
    assert events == ["open", "closed"]


def test_viewer_starts_the_prepared_monitored_id_without_reloading(
    monkeypatch, tmp_path
):
    module = load("streaming/zenapi_streaming.py")
    channel = NS(close=Mock())
    service = NS(
        get_available_experiments=AsyncMock(return_value=NS(experiments=[])),
        get_image_output_path=AsyncMock(
            return_value=NS(image_output_path=str(tmp_path))
        ),
        load=AsyncMock(),
        start_experiment=AsyncMock(),
    )
    monkeypatch.setattr(module, "initialize_zenapi", Mock(return_value=(channel, [])))
    monkeypatch.setattr(module, "ExperimentServiceStub", Mock(return_value=service))
    result = asyncio.run(
        module.start_experiment(czi_name="new", experiment_id="prepared-id")
    )
    assert result == "prepared-id"
    service.load.assert_not_called()
    assert service.start_experiment.await_args.args[0].experiment_id == "prepared-id"
    channel.close.assert_called_once()
