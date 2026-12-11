# ruff: noqa: E402 -- imports follow the direct-script path bootstrap.
# Allow direct execution from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio

from zen_api.workflows.v3beta import (
    WorkflowServiceGetAvailableJobTemplatesRequest,
    WorkflowServiceStub,
)
from zen_api_utils.misc import open_zen_channel

from python_examples.shared.paths import CONFIG_DIR


async def main():

    # get the gRPC channel and the metadata
    async with open_zen_channel(CONFIG_DIR / "config.ini") as (channel, metadata):
        workflow_service = WorkflowServiceStub(channel=channel, metadata=metadata)

        response = await workflow_service.get_available_job_templates(
            WorkflowServiceGetAvailableJobTemplatesRequest(category="", subcategory="")
        )

        for job_template in response.job_templates:
            print(f"- {job_template.name}:")
            print(f"    - Description: {job_template.description}")
            print(f"    - Category: {job_template.category}")
            print(f"    - Subcategory: {job_template.subcategory}")


if __name__ == "__main__":
    asyncio.run(main())
