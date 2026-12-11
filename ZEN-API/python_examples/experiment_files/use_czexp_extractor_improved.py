"""H08: read a CZEXP and export a reduced plan/optional CZMBI, entirely offline.

Importing this module does not read or write files. Creating a CZMBI is an
export, not modification of CZEXP XML; the experimental extra is not needed.
"""

# ruff: noqa: E402 -- imports follow the direct-script path bootstrap.
# Allow running this file directly from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import json

from zen_api_utils.extract_czexp_plan import (
    UnsupportedCzmbiProjectionError,
    extract_plan,
    reduce_plan,
    write_czmbi_from_json,
)

from python_examples.shared.paths import DATA_DIR, OUTPUT_DIR, require_file

EXPERIMENT_FILE = DATA_DIR / "ZEN_API_Test_CD7_Random_Positions.czexp"
OUTPUT_FOLDER = OUTPUT_DIR / "extractor_improved"
BLOCK_INDEX = 0
EXPORT_CZMBI = True  # Only compatible split-scene plans can be projected to CZMBI.


def export_plan(
    source: Path,
    output_folder: Path,
    *,
    block_index: int = 0,
    export_czmbi: bool = True,
) -> Path:
    """Write new outputs without changing the source or overwriting older exports."""
    require_file(source)
    plan = extract_plan(source)
    blocks = plan["acquisition_blocks"]
    if block_index < 0 or block_index >= len(blocks):
        raise ValueError(
            f"No acquisition block {block_index}; plan contains {len(blocks)} blocks"
        )
    block = blocks[block_index]
    for key in (
        "dimensions",
        "individual_scene_dimensions",
        "well_count",
        "position_count",
        "planned_czi_count",
    ):
        print(f"{key}: {block[key]}")
    outputs = block["planned_outputs"]
    if outputs:
        first = outputs[0]
        print(
            "First output:",
            first["suggested_filename"],
            first["dimensions"],
            first["well_ids"],
        )
    else:
        print("No planned CZI outputs in this block")
    json_path = output_folder / f"{source.stem}.reduced.plan.json"
    czmbi_path = output_folder / f"{source.stem}.czmbi"
    for target in [json_path] + ([czmbi_path] if export_czmbi else []):
        if target.resolve() == source.resolve() or target.exists():
            raise FileExistsError(f"Refusing to overwrite {target}")
    output_folder.mkdir(parents=True, exist_ok=True)
    with json_path.open("x", encoding="utf-8") as stream:
        json.dump(reduce_plan(plan), stream, indent=2)
        stream.write("\n")
    print("Wrote:", json_path)
    if export_czmbi:
        try:
            # CZMBI generation exports the complete reduced plan, not just the displayed block.
            write_czmbi_from_json(json_path, czmbi_path)
        except UnsupportedCzmbiProjectionError as error:
            print(f"CZMBI skipped: {error}. The JSON plan remains available.")
        else:
            print("Wrote:", czmbi_path)
    return json_path


def main() -> None:
    export_plan(
        EXPERIMENT_FILE,
        OUTPUT_FOLDER,
        block_index=BLOCK_INDEX,
        export_czmbi=EXPORT_CZMBI,
    )


if __name__ == "__main__":
    main()
