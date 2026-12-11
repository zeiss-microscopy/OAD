"""Build utility distributions; experimental XML editing is an explicit opt-in."""

import shutil
import subprocess
import sys
import tempfile
import tomllib
from argparse import ArgumentParser
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
from packaging.version import Version

ROOT = Path(__file__).resolve().parents[1]


def read_project(path: Path, expected_name: str) -> dict:
    project = tomllib.loads((path / "pyproject.toml").read_text(encoding="utf-8"))[
        "project"
    ]
    if canonicalize_name(project["name"]) != canonicalize_name(expected_name):
        raise ValueError(f"Expected {expected_name} project at {path}")
    Version(project["version"])
    return project


def require_compatible(dependencies: list[str], name: str, version: str) -> None:
    matches = [
        Requirement(value)
        for value in dependencies
        if canonicalize_name(Requirement(value).name) == canonicalize_name(name)
    ]
    if len(matches) != 1 or not matches[0].specifier:
        raise ValueError(
            f"An explicit compatibility requirement for {name} is required"
        )
    if not matches[0].specifier.contains(Version(version), prereleases=True):
        raise ValueError(f"Selected {name} {version} does not satisfy {matches[0]}")


def selected_projects(
    utils_path: Path, experimental_path: Path, *, include_experimental: bool = False
):
    """Do not even inspect the optional project unless explicitly selected."""
    if not isinstance(include_experimental, bool):
        raise ValueError("include_experimental must be an explicit boolean")
    base = read_project(utils_path, "zen_api_utils")
    selected = [(utils_path, base)]
    if include_experimental:
        extra = read_project(experimental_path, "zen_api_utils_experimental")
        require_compatible(extra["dependencies"], "zen_api_utils", base["version"])
        require_compatible(
            base["optional-dependencies"]["experimental"],
            "zen_api_utils_experimental",
            extra["version"],
        )
        selected.append((experimental_path, extra))
    return selected


def build_project(path: Path, destination: Path, *, no_isolation: bool = False) -> None:
    """Validate fresh wheel/sdist outputs before copying them to the destination."""
    with tempfile.TemporaryDirectory(prefix="zen-utils-build-") as folder:
        fresh = Path(folder)
        command = [sys.executable, "-m", "build", "--outdir", str(fresh)]
        if no_isolation:
            command.append("--no-isolation")
        subprocess.run([*command, str(path.resolve())], check=True)
        artifacts = sorted([*fresh.glob("*.whl"), *fresh.glob("*.tar.gz")])
        if not any(p.suffix == ".whl" for p in artifacts) or not any(
            p.name.endswith(".tar.gz") for p in artifacts
        ):
            raise RuntimeError(f"Expected both wheel and source archive for {path}")
        subprocess.run(
            [sys.executable, "-m", "twine", "check", *map(str, artifacts)], check=True
        )
        destination.mkdir(parents=True, exist_ok=True)
        for artifact in artifacts:
            shutil.copy2(artifact, destination / artifact.name)


def main(argv=None) -> int:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--utils-path", type=Path, default=ROOT / "zen_api_utils")
    parser.add_argument(
        "--experimental-path", type=Path, default=ROOT / "zen_api_utils_experimental"
    )
    parser.add_argument(
        "--include-experimental",
        action="store_true",
        default=False,
        help="Also build the unsupported XML editor (default: disabled)",
    )
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Validate selection and emit versions without building",
    )
    parser.add_argument(
        "--output-root",
        type=Path,
        help="Place outputs under ROOT/<package>; default: each project's dist directory",
    )
    parser.add_argument(
        "--no-isolation",
        action="store_true",
        help="Use already installed build dependencies",
    )
    args = parser.parse_args(argv)
    try:
        selected = selected_projects(
            args.utils_path,
            args.experimental_path,
            include_experimental=args.include_experimental,
        )
        # Validate the complete selection before building either project.
        print(f"utils_version={selected[0][1]['version']}", flush=True)
        if args.include_experimental:
            print(f"experimental_version={selected[1][1]['version']}", flush=True)
        if not args.check_only:
            for path, project in selected:
                destination = (
                    args.output_root / project["name"]
                    if args.output_root
                    else path / "dist"
                )
                build_project(path, destination, no_isolation=args.no_isolation)
    except (
        ValueError,
        KeyError,
        OSError,
        RuntimeError,
        subprocess.CalledProcessError,
    ) as error:
        print(str(error), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
