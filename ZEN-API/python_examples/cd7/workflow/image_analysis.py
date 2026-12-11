#################################################################
# File        : image_analysis.py
# Institution : Carl Zeiss Microscopy GmbH
#
# Reads a CZI file and runs a simple Otsu-threshold based object
# detection on every Z-plane of the first channel.
# Called by the analysis worker in analysis_queue.py.
#
# Copyright(c) 2025 Carl Zeiss AG, Germany. All Rights Reserved.
#
# Permission is granted to use, modify and distribute this code,
# as long as this copyright notice remains part of the code.
#################################################################


# ruff: noqa: E402 -- imports follow the direct-script path bootstrap.
# Allow running this file directly from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

# Compatibility names for older imports. Both workflows use cd7.common directly.
from python_examples.cd7.common.image_analysis import (
    _run_analysis_sync as _run_analysis_sync,
)
from python_examples.cd7.common.image_analysis import (
    run_analysis as run_analysis,
)
