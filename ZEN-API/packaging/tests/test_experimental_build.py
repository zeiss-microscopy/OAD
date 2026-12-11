"""Default-off build selection and workflow gates for the unsupported editor."""

import importlib.util
import subprocess
import tomllib
from pathlib import Path
from unittest.mock import Mock

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
CONDITION = (
    "github.event_name == 'workflow_dispatch' && inputs.build_experimental == true"
)


def builder():
    spec = importlib.util.spec_from_file_location(
        "utility_builder", ROOT / "packaging/build_utils_packages.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def projects(
    tmp_path,
    *,
    base_version="0.3.0",
    extra_version="0.1.0",
    dependency="zen_api_utils>=0.3.0,<0.4",
):
    base = tmp_path / "base"
    base.mkdir()
    extra = tmp_path / "optional"
    extra.mkdir()
    (base / "pyproject.toml").write_text(f'''[project]
name="zen_api_utils"
version="{base_version}"
[project.optional-dependencies]
experimental=["zen_api_utils_experimental>=0.1.0,<0.2"]
''')
    (extra / "pyproject.toml").write_text(f'''[project]
name="zen_api_utils_experimental"
version="{extra_version}"
dependencies=["{dependency}"]
''')
    return base, extra


def test_default_never_reads_or_builds_experimental_project(tmp_path, monkeypatch):
    module = builder()
    base, extra = projects(tmp_path)
    # Default build must work without the optional checkout.
    (extra / "pyproject.toml").unlink()
    build = Mock()
    monkeypatch.setattr(module, "build_project", build)
    assert (
        module.main(["--utils-path", str(base), "--experimental-path", str(extra)]) == 0
    )
    assert build.call_count == 1
    assert build.call_args.args == (base, base / "dist")
    assert not (extra / "dist").exists()


def test_selected_builds_both_with_independent_versions(tmp_path, monkeypatch):
    module = builder()
    base, extra = projects(tmp_path)
    build = Mock()
    monkeypatch.setattr(module, "build_project", build)
    assert (
        module.main(
            [
                "--utils-path",
                str(base),
                "--experimental-path",
                str(extra),
                "--include-experimental",
                "--output-root",
                str(tmp_path / "out"),
            ]
        )
        == 0
    )
    assert [call.args for call in build.call_args_list] == [
        (base, tmp_path / "out/zen_api_utils"),
        (extra, tmp_path / "out/zen_api_utils_experimental"),
    ]


@pytest.mark.parametrize(
    ("base_version", "extra_version"), [("0.4.0", "0.1.0"), ("0.3.0", "0.2.0")]
)
def test_incompatible_pair_fails_before_any_build(
    tmp_path, monkeypatch, base_version, extra_version
):
    module = builder()
    base, extra = projects(
        tmp_path, base_version=base_version, extra_version=extra_version
    )
    build = Mock()
    monkeypatch.setattr(module, "build_project", build)
    assert (
        module.main(
            [
                "--utils-path",
                str(base),
                "--experimental-path",
                str(extra),
                "--include-experimental",
            ]
        )
        == 2
    )
    build.assert_not_called()


def test_check_only_emits_versions_without_building(tmp_path, monkeypatch, capsys):
    module = builder()
    base, extra = projects(tmp_path)
    build = Mock()
    monkeypatch.setattr(module, "build_project", build)
    assert (
        module.main(
            [
                "--utils-path",
                str(base),
                "--experimental-path",
                str(extra),
                "--include-experimental",
                "--check-only",
            ]
        )
        == 0
    )
    assert (
        capsys.readouterr().out == "utils_version=0.3.0\nexperimental_version=0.1.0\n"
    )
    build.assert_not_called()


def test_programmatic_selection_rejects_false_string(tmp_path):
    module = builder()
    base, extra = projects(tmp_path)
    with pytest.raises(ValueError, match="explicit boolean"):
        module.selected_projects(base, extra, include_experimental="false")


def test_build_checks_only_fresh_artifacts_and_propagates_failure(
    tmp_path, monkeypatch
):
    module = builder()
    destination = tmp_path / "dist"
    destination.mkdir()
    unrelated = destination / "previous.whl"
    unrelated.write_bytes(b"previous")
    calls = []

    def run(command, *, check):
        calls.append(command)
        if "build" in command:
            fresh = Path(command[command.index("--outdir") + 1])
            (fresh / "new.whl").write_bytes(b"new")
            (fresh / "new.tar.gz").write_bytes(b"source")

    monkeypatch.setattr(module.subprocess, "run", run)
    module.build_project(tmp_path, destination, no_isolation=True)
    assert "--no-isolation" in calls[0]
    assert not any("previous.whl" in value for value in calls[1])
    assert (destination / "new.whl").read_bytes() == b"new"
    assert unrelated.read_bytes() == b"previous"
    monkeypatch.setattr(
        module.subprocess,
        "run",
        Mock(side_effect=subprocess.CalledProcessError(1, ["build"])),
    )
    with pytest.raises(subprocess.CalledProcessError):
        module.build_project(tmp_path, destination)


def test_every_experimental_step_is_guarded_by_explicit_dispatch_checkbox():
    data = yaml.load(
        (ROOT.parent / ".github/workflows/deploy-zen-api-docs.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    checkbox = data["on"]["workflow_dispatch"]["inputs"]["build_experimental"]
    assert checkbox["type"] == "boolean" and checkbox["default"] == "false"
    experimental = []
    for name, job in data["jobs"].items():
        if name == "settings":
            continue
        for step in job["steps"]:
            text = (
                "\n".join(
                    line for line in step.get("run", "").splitlines()
                    if not line.lstrip().startswith("assert ")
                )
                + str(step.get("working-directory", ""))
                + str(step.get("with", {}))
            )
            if "zen_api_utils_experimental" in text or "--include-experimental" in text:
                assert step.get("if") == CONDITION, step
                experimental.append(step)
    assert experimental
    assert any(
        'experimental_wheels[0]' in s.get("run", "")
        for s in experimental
    )
    assert any(
        "pytest ZEN-API/zen_api_utils_experimental/tests" in s.get("run", "")
        for s in experimental
    )
    assert any(
        'python -m build "ZEN-API/zen_api_utils_experimental"' in s.get("run", "")
        for s in experimental
    )
    assert any("actions/upload-artifact@" in s.get("uses", "") for s in experimental)
    # Every execution path that remains when unchecked/tag-triggered is base-only.
    for name, job in data["jobs"].items():
        if name == "settings":
            continue
        for step in job["steps"]:
            if step.get("if") == CONDITION:
                continue
            assert "[dev,omezarr,experimental]" not in step.get("run", "")
            assert 'pip install "ZEN-API/zen_api_utils_experimental' not in step.get("run", "")


def test_powershell_opt_in_preserves_feed_restore_and_routes_to_shared_builder():
    text = (ROOT / "zen_api_utils/build_package.ps1").read_text()
    assert "[switch]$IncludeExperimental = $false" in text
    assert "if ($IncludeExperimental)" in text
    assert '$buildArguments += "--include-experimental"' in text
    assert "packaging/build_utils_packages.py" in text
    assert "finally" in text and "SetEnvironmentVariable($name" in text
    assert "$LASTEXITCODE -ne 0" in text


def test_optional_all_extra_still_does_not_include_experimental():
    base = tomllib.loads((ROOT / "zen_api_utils/pyproject.toml").read_text())["project"]
    assert not any(
        "experimental" in req for req in base["optional-dependencies"]["all"]
    )
