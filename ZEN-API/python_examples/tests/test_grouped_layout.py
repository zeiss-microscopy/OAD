"""Check grouped imports, relocated assets and execution from an unrelated cwd."""

import ast
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from python_examples.shared.paths import (
    CONFIG_DIR,
    DATA_DIR,
    EXAMPLES_DIR,
    MODELS_DIR,
    OUTPUT_DIR,
)

REPO = EXAMPLES_DIR.parent


def subprocess_environment():
    # Preserve the active test dependencies while deliberately excluding the
    # repository root: a directly executed file must bootstrap that itself.
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONPATH"] = os.pathsep.join(
        str(Path(value).resolve())
        for value in sys.path
        if value and Path(value).resolve() != REPO
    )
    return env


def test_local_imports_resolve_to_existing_grouped_modules():
    for path in EXAMPLES_DIR.rglob("*.py"):
        if "__pycache__" in path.parts:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (
                not isinstance(node, ast.ImportFrom)
                or not node.module
                or not node.module.startswith("python_examples")
            ):
                continue
            target = REPO.joinpath(*node.module.split("."))
            assert (
                target.with_suffix(".py").is_file()
                or (target / "__init__.py").is_file()
            ), (path, node.module)


@pytest.mark.parametrize(
    ("relative_path", "setting", "expected"),
    [
        (
            "hardware/zenapi_stage_LM_stagemarks.py",
            "stagemarks_path",
            DATA_DIR / "StageMarks_Brainslide_CD7.czstm",
        ),
        ("hardware/zenapi_utils_readonly.py", "CONFIG_FILE", CONFIG_DIR / "config.ini"),
        ("focus/zenapi_utils_focus.py", "CONFIG_FILE", CONFIG_DIR / "config.ini"),
        (
            "acquisition/zenapi_guidedacq_improved.py",
            "OVERVIEW_FILE",
            DATA_DIR / "OverViewScan.czi",
        ),
        (
            "acquisition/assign_stage_positions_to_wells.py",
            "EMPTY_EXPERIMENT",
            DATA_DIR / "ZEN_API_Test_CD7_empty_W96.czexp",
        ),
        (
            "acquisition/run_experiment_well_positions_improved.py",
            "TARGET_FOLDER",
            OUTPUT_DIR / "wellpositions_improved",
        ),
        (
            "experiment_files/extract_experiment_positions.py",
            "DEFAULT_EXPERIMENT",
            DATA_DIR / "ZEN_API_Test_CD7_Random_Positions.czexp",
        ),
        (
            "experiment_files/use_czexp_extractor_improved.py",
            "EXPERIMENT_FILE",
            DATA_DIR / "ZEN_API_Test_CD7_Random_Positions.czexp",
        ),
        (
            "cd7/workflow/workflow_config.py",
            "CONFIG_FILE",
            CONFIG_DIR / "my_config.ini",
        ),
        (
            "cd7/workflow_improved/workflow_config.py",
            "CONFIG_FILE",
            CONFIG_DIR / "my_config.ini",
        ),
    ],
)
def test_direct_file_import_resolves_resources_from_any_cwd(
    relative_path, setting, expected, tmp_path
):
    script = EXAMPLES_DIR / relative_path
    code = 'import json, runpy, sys; values = runpy.run_path(sys.argv[1], run_name="layout_probe"); print(json.dumps(str(values[sys.argv[2]])))'
    result = subprocess.run(
        [sys.executable, "-c", code, str(script), setting],
        cwd=tmp_path,
        env=subprocess_environment(),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout.splitlines()[-1]) == str(expected)


def test_offline_position_export_runs_as_a_script_outside_repository(tmp_path):
    destination = tmp_path / "positions.csv"
    result = subprocess.run(
        [
            sys.executable,
            str(EXAMPLES_DIR / "experiment_files/extract_experiment_positions.py"),
            "--output",
            str(destination),
        ],
        cwd=tmp_path,
        env=subprocess_environment(),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert destination.is_file()
    assert "stage_x_um" in destination.read_text()
    assert len(destination.read_text().splitlines()) > 1


@pytest.mark.parametrize(
    "script",
    [
        "cd7/zenapi_cd7_utils.py",
        "experimental/zenapi_experimental_czexp_edit.py",
        "streaming/zenapi_streaming_benchmark.py",
        "streaming/zenapi_stream2omezarr_experiment.py",
    ],
)
def test_existing_cli_help_runs_outside_repository(script, tmp_path):
    result = subprocess.run(
        [sys.executable, str(EXAMPLES_DIR / script), "--help"],
        cwd=tmp_path,
        env=subprocess_environment(),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert "usage:" in result.stdout


def test_catalog_covers_all_tutorial_and_helper_files_and_links_exist():
    # Root is an index; detailed catalogs live with each topic.
    targets = set()
    for readme in EXAMPLES_DIR.rglob("README.md"):
        for target in re.findall(r"\]\(([^)]+)\)", readme.read_text()):
            if "://" in target or target.startswith("#"):
                continue
            resolved = (readme.parent / target.split("#")[0]).resolve()
            assert resolved.exists(), (readme, target)
            targets.add(resolved)
    for path in EXAMPLES_DIR.rglob("*.py"):
        if (
            path.name == "__init__.py"
            or "__pycache__" in path.parts
            or "tests" in path.parts
        ):
            continue
        assert path.resolve() in targets, path


def test_shared_config_and_assets_are_at_their_documented_locations():
    assert (CONFIG_DIR / "config.ini").is_file()
    assert (CONFIG_DIR / "cd7_profile.template.json").is_file()
    assert DATA_DIR == Path(os.environ["ZEN_API_EXAMPLES_DATA_DIR"]).resolve()
    assert (DATA_DIR / "StageMarks_Brainslide_CD7.czstm").is_file()
    assert (MODELS_DIR / "LiveDenoise_DAPI.czann").is_file()
    assert CONFIG_DIR.parent == MODELS_DIR.parent == OUTPUT_DIR.parent == EXAMPLES_DIR
