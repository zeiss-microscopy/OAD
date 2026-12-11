"""Load and run a single-CZI experiment from a Python script.

Edit the settings below and run this file from your Python environment or IDE.
ZEN must be configured for the intended acquisition. Split-scene output is
not supported by this helper. Hardware validation of these additions is pending.
"""

# ruff: noqa: E402 -- imports follow the direct-script path bootstrap.
# Allow running this file directly from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio

from zen_api.acquisition.v1beta import ExperimentServiceStub
from zen_api_utils.experiment import run_experiment_from_path, stop_experiment
from zen_api_utils.misc import RpcTimeoutPolicy, open_zen_channel

from python_examples.shared.paths import CONFIG_DIR

CONFIG_FILE = CONFIG_DIR / "config.ini"

# This is a path on the ZEN computer, not necessarily on the Python client.
EXPERIMENT_PATH = r"C:\Experiments\one.czexp"
OUTPUT_NAME = "example"  # The helper appends a unique suffix to avoid collisions.

# Optional: collect the acquired CZI into a client-side folder.
# Leave None to return only its server path. Set a Path when this script can
# directly access ZEN's output files, for example when running on the ZEN PC.
# For a remote client, a custom server_path_resolver must map shared folders.
COLLECT_TO: Path | None = None


async def main() -> None:
    async with open_zen_channel(CONFIG_FILE, timeout_policy=RpcTimeoutPolicy()) as (
        channel,
        metadata,
    ):
        experiment_service = ExperimentServiceStub(channel=channel, metadata=metadata)

        # Record the experiment ID as soon as it is loaded, before acquisition
        # starts. An error handler can then stop only the run owned by us.
        owned_experiment_ids: list[str] = []
        try:
            result = await run_experiment_from_path(
                experiment_service,
                EXPERIMENT_PATH,
                output_name=OUTPUT_NAME,
                destination=COLLECT_TO,
                # Path uses the same filesystem path on client and server here.
                # It is only needed when local collection is requested.
                server_path_resolver=Path if COLLECT_TO is not None else None,
                on_loaded=owned_experiment_ids.append,
            )
            print("Experiment ID:", result.experiment_id)
            print("CZI path on the ZEN computer:", result.server_image_path)
            if result.local_image_path is not None:
                print("Collected CZI:", result.local_image_path)

        except BaseException:
            # On errors or cancellation, make a bounded attempt to stop our run.
            # A timeout does not prove that the microscope has stopped.
            if owned_experiment_ids:
                try:
                    async with asyncio.timeout(10):
                        await stop_experiment(
                            experiment_service, owned_experiment_ids[-1]
                        )
                except Exception as error:
                    print("Could not confirm acquisition stop:", error)
            raise  # Preserve the original error for the caller.


if __name__ == "__main__":
    asyncio.run(main())
