"""EXPERIMENTAL XML editing — unsupported by ZEISS; use at your own risk.

Offline only; does not connect to ZEN or acquire images. Install with:
  pip install './zen_api_utils[experimental]' ./zen_api_utils_experimental
Example:
  python zenapi_experimental_czexp_edit.py base.czexp new.czexp --position-m 0.01 0.02 0.001
Validate the output in ZEN and on the intended instrument before acquisition.
"""

# ruff: noqa: E402 -- imports follow the direct-script path bootstrap.
# Allow running this file directly from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


import argparse


def main(args) -> None:
    try:
        from zen_api_utils_experimental.czexp_editor import CzexpEditor
    except ImportError as error:
        raise SystemExit(
            "Install zen_api_utils[experimental] and its matching optional distribution first"
        ) from error
    editor = CzexpEditor.from_file(args.source, block_index=args.block)
    if args.position_m:
        editor.set_position(*args.position_m)
    if args.stack_range_m:
        editor.set_zstack_range(
            *args.stack_range_m, expected_mode=args.stack_mode, interval_m=args.step_m
        )
    print("Saved experimental experiment:", editor.save(args.destination))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("destination", help="New filename; existing files are refused")
    parser.add_argument(
        "--block", type=int, default=0, help="Ordinal among active acquisition blocks"
    )
    parser.add_argument("--position-m", nargs=3, type=float, metavar=("X", "Y", "Z"))
    parser.add_argument(
        "--stack-range-m", nargs=2, type=float, metavar=("FIRST", "LAST")
    )
    parser.add_argument("--stack-mode", choices=["CurrentZ", "FixedZ"])
    parser.add_argument("--step-m", type=float)
    args = parser.parse_args()
    if args.stack_range_m and not args.stack_mode:
        parser.error("A Z-stack edit requires explicit CurrentZ or FixedZ mode")
    if not args.position_m and not args.stack_range_m:
        parser.error("Select a position or Z-stack modification")
    main(args)
