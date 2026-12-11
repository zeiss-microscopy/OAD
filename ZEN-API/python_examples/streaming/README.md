# Streaming

Live pixel reception, Qt viewers, benchmarking and OME-Zarr output. GUI/model examples require their optional Qt/qasync/model dependencies.

| Example or helper | Entry points | Brief description |
| --- | --- | --- |
| [zenapi_pixel_stream_basic.py](zenapi_pixel_stream_basic.py) | `decode_frame(...), MainWindow, main()` | Poll pixel frames and display them in a Qt viewer. |
| [zenapi_stream2omezarr_experiment.py](zenapi_stream2omezarr_experiment.py) | `stream_experiment(...), main()` | Stream an experiment to OME-Zarr with metadata, pyramids and validation. |
| [zenapi_stream_omezarr_simple.py](zenapi_stream_omezarr_simple.py) | `main()` | Small editable-script example calling the OME-Zarr streaming helper. |
| [zenapi_streaming.py](zenapi_streaming.py) | `MainWindow, main(...)` | Display streamed frames with optional threshold or model processing. |
| [zenapi_streaming_benchmark.py](zenapi_streaming_benchmark.py) | `benchmark_stream(...), main()` | Measure stream throughput and export CSV/PNG benchmark results. |

See the [main example catalog](../README.md) for setup, shared resources and running instructions.

The basic polling viewer requires the `GetNextFrame` messages added in generated API **2026.11.1**. On older clients it reports a capability error before opening a channel. The monitor-based viewer remains usable with the checked-in 2026.5.1 and 2026.7.1 APIs.

Decoding and throughput metrics delegate to `zen_api_utils.streaming.frames` and `metrics`. The benchmark still times decoding, excludes its initial warm-up frame and uses the same frame/time stopping rules. Its contiguous byte payloads remain zero-copy; no performance improvement is claimed. Pure decoder/metric tests do not import the Qt viewers.
