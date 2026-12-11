#################################################################
# File        : zenapi_definite_focus_find_improved.py
# Institution : Carl Zeiss Microscopy GmbH
#
#
# Copyright(c) 2025 Carl Zeiss AG, Germany. All Rights Reserved.
#
# Permission is granted to use, modify and distribute this code,
# as long as this copyright notice remains part of the code.
#################################################################

"""H04: bounded Definite Focus find/store/recall on supported microscopes.

Definite Focus is not CD7-only. For CD7 immersion, use the CD7 profile/tracker
and a calibrated approach policy instead of this generic displacement demo.
"""

# ruff: noqa: E402 -- imports follow the direct-script path bootstrap.
# Allow running this file directly from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio

from zen_api_utils.validation import AxisRange

from python_examples.focus.zenapi_utils_definite_focus import run_example
from python_examples.shared.paths import CONFIG_DIR

# Comparison entry point. The maintained recipe lives in zenapi_utils_definite_focus.
CONFIG_FILE = CONFIG_DIR / "config.ini"
START_Z_M: float | None = None
SURFACE_WINDOW_M: AxisRange | None = None
STORE_AND_RECALL = True
DEMO_DISPLACEMENT_M: float | None = None


async def main() -> None:
    await run_example(
        CONFIG_FILE,
        start_z_m=START_Z_M,
        bounds=SURFACE_WINDOW_M,
        store_and_recall=STORE_AND_RECALL,
        demo_displacement_m=DEMO_DISPLACEMENT_M,
    )


if __name__ == "__main__":
    asyncio.run(main())
