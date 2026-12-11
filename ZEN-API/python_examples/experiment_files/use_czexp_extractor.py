"""Example: use the ZEN experiment extractor from another Python script."""

from __future__ import annotations

# ruff: noqa: E402 -- imports follow the direct-script path bootstrap.
# Allow running this file directly from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import json
import logging

from zen_api_utils.extract_czexp_plan import (
    UnsupportedCzmbiProjectionError,
    extract_plan,
    reduce_plan,
    write_czmbi_from_json,
)

from python_examples.shared.paths import DATA_DIR, OUTPUT_DIR, require_file

LOGGER = logging.getLogger(__name__)

# CZMBI requires one planned CZI output per scene.
experiment_path = DATA_DIR / "ZEN_API_Well_Activation2_no_carrier_mode.czexp"

OUTPUT_FOLDER = OUTPUT_DIR / "extractor_legacy"


def main() -> None:
    require_file(experiment_path)
    OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)
    if (OUTPUT_FOLDER / (experiment_path.stem + ".czmbi")).exists():
        raise FileExistsError("CZMBI output exists; choose another OUTPUT_FOLDER")

    # Extract the complete plan as ordinary Python dictionaries and lists.
    plan = extract_plan(experiment_path)
    block = plan["acquisition_blocks"][0]

    print("Complete acquisition dimensions:", block["dimensions"])
    print("Individual scene dimensions:", block["individual_scene_dimensions"])
    print("Wells:", block["well_count"])
    print("Positions:", block["position_count"])
    print("Planned CZI files:", block["planned_czi_count"])

    # Access a planned split-scene CZI directly.
    first_output = block["planned_outputs"][0]
    print("First suggested filename:", first_output["suggested_filename"])
    print("First output dimensions:", first_output["dimensions"])
    first_well = first_output["well_ids"][0] if first_output["well_ids"] else None
    print("First output well:", first_well)

    # Remove internal ZEN IDs before passing the plan to another component.
    reduced_plan = reduce_plan(plan)

    # Persist the plan as the inspectable handoff for CZMBI generation.
    output_path = OUTPUT_FOLDER / (
        experiment_path.stem + ".programmatic.reduced.plan.json"
    )
    with output_path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(reduced_plan, indent=2) + "\n")
    print("Wrote:", output_path)

    # Attempt CZMBI generation; aggregate multi-scene outputs are skipped with a warning.
    czmbi_path = OUTPUT_FOLDER / (experiment_path.stem + ".czmbi")
    try:
        write_czmbi_from_json(output_path, czmbi_path)
    except UnsupportedCzmbiProjectionError as error:
        logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")
        LOGGER.warning(
            "%s CZMBI was skipped; the JSON plan is available at %s", error, output_path
        )
        raise SystemExit(1) from None
    else:
        print("Wrote:", czmbi_path)


if __name__ == "__main__":
    main()
