"""Small example-only checks for saving clones and preserving existing outputs."""

from pathlib import Path

from zen_api_utils.experiment import save_experiment


async def save_experiment_checked(
    exp, expservice, expname="MyExperiment", overwrite=False
):
    """Stop the example when ZEN rejects a save; never continue as if it succeeded."""
    if not await save_experiment(exp, expservice, expname=expname, overwrite=overwrite):
        raise RuntimeError(f"ZEN could not save experiment {expname!r}")


def require_new_output(folder: str | Path, basename: str) -> Path:
    """Never delete an earlier acquisition to make room for this demonstration."""
    path = Path(folder) / f"{basename}.czi"
    if path.exists():
        raise FileExistsError(
            f"Output already exists: {path}. Choose a new output name."
        )
    return path


async def run_with_status(operation, observation):
    """Await the operation and own its optional status observer on every exit."""
    import asyncio

    work = asyncio.create_task(operation)
    observer = asyncio.create_task(observation)
    try:
        done, _ = await asyncio.wait(
            {work, observer}, return_when=asyncio.FIRST_COMPLETED
        )
        if observer in done:
            await observer  # Propagate observation errors; normal end is allowed.
        return await work
    finally:
        for task in (work, observer):
            if not task.done():
                task.cancel()
        await asyncio.gather(work, observer, return_exceptions=True)
