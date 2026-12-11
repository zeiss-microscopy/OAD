# ruff: noqa: E402 -- imports follow the direct-script path bootstrap.
# Allow direct execution from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio

from zen_api.workflows.v3beta import WorkflowServiceStub
from zen_api_utils.misc import open_zen_channel, set_logging
from zen_api_utils.workflow import (
    get_all_job_templates,
    get_zen_api_job_templates,
)

from python_examples.shared.paths import CONFIG_DIR

logger = set_logging()


async def main():

    # get the gRPC channel and the metadata
    async with open_zen_channel(CONFIG_DIR / "config.ini") as (channel, metadata):
        workflow_service = WorkflowServiceStub(channel=channel, metadata=metadata)

        await get_all_job_templates(workflow_service)
        await get_zen_api_job_templates(workflow_service)


if __name__ == "__main__":
    asyncio.run(main())
