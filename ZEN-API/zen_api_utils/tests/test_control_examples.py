"""Examples import without connecting and run against fake service boundaries."""

import asyncio
import importlib.util
import os
import subprocess
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT_EXAMPLES = [
    "hardware/zenapi_utils_readonly.py",
    "focus/zenapi_utils_focus.py",
    "acquisition/zenapi_utils_acquisition.py",
    "focus/zenapi_utils_definite_focus.py",
    "hardware/zenapi_utils_stage_motion.py",
]
CLI_EXAMPLES = [
    "cd7/zenapi_cd7_utils.py",
    "experimental/zenapi_experimental_czexp_edit.py",
]


def load_example(name):
    spec = importlib.util.spec_from_file_location(
        Path(name).stem, ROOT / "python_examples" / name
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("name", SCRIPT_EXAMPLES)
def test_python_script_import_does_not_connect(name, monkeypatch):
    from zen_api_utils import misc

    initialize = Mock(side_effect=AssertionError("Import must not connect to ZEN"))
    monkeypatch.setattr(misc, "initialize_zenapi", initialize)
    module = load_example(name)
    assert callable(module.main)
    initialize.assert_not_called()


@pytest.mark.parametrize("name", CLI_EXAMPLES)
def test_remaining_cli_example_help_does_not_connect(name):
    result = subprocess.run(
        [sys.executable, str(ROOT / "python_examples" / name), "--help"],
        capture_output=True,
        text=True,
        timeout=10,
        env=os.environ.copy(),
    )
    assert result.returncode == 0, result.stderr
    assert "usage:" in result.stdout


@pytest.fixture
def fake_connection(monkeypatch):
    events = []

    @asynccontextmanager
    async def open_channel(config, **kwargs):
        events.append(("open", config))
        try:
            yield object(), []
        finally:
            events.append(("closed", config))

    def install(module):
        monkeypatch.setattr(module, "open_zen_channel", open_channel)
        return events

    return install


def test_focus_script_reads_only_until_operations_are_configured(
    monkeypatch, fake_connection
):
    example = load_example("focus/zenapi_utils_focus.py")
    fake_connection(example)
    monkeypatch.setattr(
        example, "get_current_z_position", AsyncMock(return_value=0.001)
    )
    move = AsyncMock(return_value=0.0011)
    swaf = AsyncMock(return_value=SimpleNamespace(z_m=0.0012, attempts=1))
    monkeypatch.setattr(example, "move_focus_to_new_z_position", move)
    monkeypatch.setattr(example, "run_software_autofocus_from_path", swaf)

    asyncio.run(example.main())
    move.assert_not_called()
    swaf.assert_not_called()

    example.TARGET_Z_M = 0.0011
    example.SWAF_EXPERIMENT_PATH = r"C:\Experiments\swaf.czexp"
    example.Z_BOUNDS_M = (0.0009, 0.0013)
    asyncio.run(example.main())
    assert move.await_args.args[1] == example.TARGET_Z_M
    assert swaf.await_args.args[2] == example.SWAF_EXPERIMENT_PATH
    assert move.await_args.kwargs["limits"].minimum_m == 0.0009


def test_definite_focus_script_requires_settings_before_connecting(fake_connection):
    example = load_example("focus/zenapi_utils_definite_focus.py")
    events = fake_connection(example)
    with pytest.raises(ValueError, match="START_Z_M and Z_BOUNDS_M"):
        asyncio.run(example.main())
    assert events == []


def test_acquisition_script_stops_its_owned_run_on_failure(
    monkeypatch, fake_connection
):
    example = load_example("acquisition/zenapi_utils_acquisition.py")
    events = fake_connection(example)

    async def fail_after_loading(*args, on_loaded, **kwargs):
        on_loaded("owned-experiment")
        raise RuntimeError("Acquisition failed")

    monkeypatch.setattr(
        example, "run_experiment_from_path", AsyncMock(side_effect=fail_after_loading)
    )
    stop = AsyncMock()
    monkeypatch.setattr(example, "stop_experiment", stop)
    with pytest.raises(RuntimeError, match="Acquisition failed"):
        asyncio.run(example.main())
    assert stop.await_args.args[1] == "owned-experiment"
    assert events[-1][0] == "closed"
