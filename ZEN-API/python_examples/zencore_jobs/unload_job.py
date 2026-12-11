# ruff: noqa: E402 -- imports follow the direct-script path bootstrap.
# Allow direct execution from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio

from zen_api.workflows.v3beta import (
    WorkflowServiceLoadJobTemplateRequest,
    WorkflowServiceStub,
    WorkflowServiceUnloadJobTemplateRequest,
)
from zen_api_utils.misc import open_zen_channel, set_logging
from zen_api_utils.workflow import is_job_template_loaded

from python_examples.shared.paths import CONFIG_DIR

logger = set_logging()


async def main():
    job_template_name = "ZEN-API Job"
    result_path = r"C:\Temp\job_result"

    # get the gRPC channel and the metadata
    async with open_zen_channel(CONFIG_DIR / "config.ini") as (channel, metadata):
        workflow_service = WorkflowServiceStub(channel=channel, metadata=metadata)

        # Load template to sandbox
        loaded = await is_job_template_loaded(workflow_service)
        logger.info(f"Is job template loaded: {loaded}")

        logger.info(f"Loading job template: {job_template_name}")
        request = WorkflowServiceLoadJobTemplateRequest(job_template_name)
        await workflow_service.load_job_template(request)

        loaded = await is_job_template_loaded(workflow_service)
        logger.info(f"Is job template loaded: {loaded}")

        # Unload job template
        logger.info("Unloading job template...")
        request = WorkflowServiceUnloadJobTemplateRequest()
        await workflow_service.unload_job_template(request)

        loaded = await is_job_template_loaded(workflow_service)
        logger.info(f"Is job template loaded: {loaded}")

        # Load template to custom folder
        logger.info(
            f'Loading job template "{job_template_name}" with result path "{result_path}"'
        )
        request = WorkflowServiceLoadJobTemplateRequest(job_template_name, result_path)
        await workflow_service.load_job_template(request)

        loaded = await is_job_template_loaded(workflow_service)
        logger.info(f"Is job template loaded: {loaded}")

        # Unload job template
        logger.info("Unloading job template...")
        request = WorkflowServiceUnloadJobTemplateRequest()
        await workflow_service.unload_job_template(request)

        loaded = await is_job_template_loaded(workflow_service)
        logger.info(f"Is job template loaded: {loaded}")


if __name__ == "__main__":
    asyncio.run(main())
