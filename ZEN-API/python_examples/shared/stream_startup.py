"""Coordinate frame reception and acquisition without importing Qt or model packages.

Ready means the RPC request has been sent, not a server subscription ack. The
API exposes no separate subscription acknowledgement. Pre-acquisition monitor
support and first-frame delivery still need verification on the actual gateway.
"""

import asyncio

from grpclib.const import Cardinality


async def receive_frames(
    channel, metadata, request, ready: asyncio.Event, *, polling=False
):
    """Send the receiver request before signalling readiness; close on cancellation."""
    from zen_api.acquisition import v1beta as api
    from zen_api_utils.compatibility import api_capabilities

    if polling:
        method = "GetNextFrameAllExperiments"
        cardinality = Cardinality.UNARY_UNARY
    elif isinstance(request, api.ExperimentStreamingServiceMonitorExperimentRequest):
        method = "MonitorExperiment"
        cardinality = Cardinality.UNARY_STREAM
    else:
        method = "MonitorAllExperiments"
        cardinality = Cardinality.UNARY_STREAM
    response_name = "ExperimentStreamingService" + method + "Response"
    with api_capabilities("Pixel receiver " + method, api, members=(response_name,)):
        response_type = getattr(api, response_name)
    while True:
        # Public grpclib streaming interface, with the same generated messages
        # and RPC paths as the generated stubs. Waiting for a frame here before
        # starting would deadlock an idle microscope.
        async with channel.request(
            "/zen_api.acquisition.v1beta.ExperimentStreamingService/" + method,
            cardinality,
            type(request),
            response_type,
            metadata=metadata,
        ) as stream:
            await stream.send_message(request, end=True)
            ready.set()
            if polling:
                response = await stream.recv_message()
                if response is None:
                    raise RuntimeError("The frame polling RPC returned no response")
                yield response
            else:
                async for response in stream:
                    yield response
        if not polling:
            return


async def receive_then_start(
    receiver, ready: asyncio.Event, start=None, *, timeout_s=30
):
    """Own receiver/readiness tasks on success, startup failure and cancellation."""
    task = asyncio.create_task(receiver)
    waiting = asyncio.create_task(ready.wait())
    try:
        if start is not None:
            done, _ = await asyncio.wait(
                {task, waiting}, timeout=timeout_s, return_when=asyncio.FIRST_COMPLETED
            )
            if task in done:
                await task  # Propagate receiver failures before starting acquisition.
                raise RuntimeError("Frame receiver ended before acquisition startup")
            if waiting not in done:
                raise TimeoutError(
                    "Frame receiver did not send its request before startup timeout"
                )
            await start()
        await task
    finally:
        for owned in (task, waiting):
            if not owned.done():
                owned.cancel()
        await asyncio.gather(task, waiting, return_exceptions=True)
