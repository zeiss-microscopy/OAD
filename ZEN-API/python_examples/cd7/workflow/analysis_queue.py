#################################################################
# File        : analysis_queue.py
# Institution : Carl Zeiss Microscopy GmbH
#
# Decouples image analysis from microscope control via an asyncio.Queue.
#
# Design:
#   Acquisition loop                 Background pipeline
#   ----------------                 -------------------
#   run_acquisition()
#          |
#          +-- create_task() ------> wait_for_file_ready()
#          |                          queue.put(czi_path)
#          |                                  |
#   continue with next well             analysis_worker()
#                                             |
#                                      queue.task_done()
#
# File polling yields through asyncio.sleep(), and run_analysis() dispatches its
# CPU-bound work to a thread. Microscope control therefore remains responsive while
# the previous CZI is analyzed.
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
from python_examples.cd7.common.analysis_queue import (
    analysis_worker as analysis_worker,
)
from python_examples.cd7.common.analysis_queue import (
    enqueue_when_ready as enqueue_when_ready,
)
from python_examples.cd7.common.analysis_queue import (
    wait_for_file_ready as wait_for_file_ready,
)
