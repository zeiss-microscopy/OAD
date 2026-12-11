#################################################################
# File        : zenapi_workflow_tools.py
# Institution : Carl Zeiss Microscopy GmbH
#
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
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


# Compatibility exports; new examples import zen_api_utils.workflow directly.
from zen_api_utils.workflow import (
    get_all_job_templates as get_all_job_templates,
)
from zen_api_utils.workflow import (
    get_job_resource_ids as get_job_resource_ids,
)
from zen_api_utils.workflow import (
    get_job_templates as get_job_templates,
)
from zen_api_utils.workflow import (
    get_resource_ids as get_resource_ids,
)
from zen_api_utils.workflow import (
    get_status as get_status,
)
from zen_api_utils.workflow import (
    get_zen_api_job_templates as get_zen_api_job_templates,
)
from zen_api_utils.workflow import (
    is_job_running as is_job_running,
)
from zen_api_utils.workflow import (
    is_job_template_loaded as is_job_template_loaded,
)
from zen_api_utils.workflow import (
    monitor_status as monitor_status,
)
from zen_api_utils.workflow import (
    print_job_template as print_job_template,
)
from zen_api_utils.workflow import (
    run_job as run_job,
)

__all__ = [
    "print_job_template",
    "get_job_templates",
    "get_all_job_templates",
    "get_zen_api_job_templates",
    "get_resource_ids",
    "is_job_template_loaded",
    "is_job_running",
    "get_status",
    "monitor_status",
    "run_job",
    "get_job_resource_ids",
]
