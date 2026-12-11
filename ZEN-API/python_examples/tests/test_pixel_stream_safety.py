"""Regression tests for pixel-stream lifecycle and boundary behavior."""

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from zen_api.acquisition.v1beta import PixelType
from zen_api_utils.streaming import pipeline as writer
from zen_api_utils.streaming.frames import decode_frame
from zen_api_utils.streaming.omezarr import (
    load_experiment_config,
    read_omezarr_axis_names,
    read_omezarr_axis_scales,
)

from python_examples.streaming import zenapi_streaming_benchmark as benchmark
from python_examples.streaming.zenapi_stream2omezarr_experiment import stream_experiment


class _FakeChannel:
    """Record whether a mocked gRPC channel was closed."""

    def __init__(self) -> None:
        self.closed = False

    def close(self) -> None:
        self.closed = True


def _frame_response() -> SimpleNamespace:
    """Build one 1x1 GRAY8 benchmark response."""
    size = SimpleNamespace(width=1, height=1)
    return SimpleNamespace(
        frame_data=SimpleNamespace(
            pixel_data=SimpleNamespace(
                raw_data=b"\x01",
                pixel_type=PixelType.GRAY8,
                size=size,
            ),
            frame_size=size,
            frame_position=SimpleNamespace(c=0),
        )
    )


def test_decode_frame_preserves_row_major_orientation() -> None:
    """The basic viewer must not rotate or flip streamed rows."""
    expected = np.array([[1, 2, 3], [4, 5, 6]], dtype=np.uint16)

    actual = decode_frame(expected.tobytes(), expected.dtype, width=3, height=2)

    np.testing.assert_array_equal(actual, expected)
    assert actual.flags.c_contiguous


def test_decode_frame_rejects_wrong_payload_size() -> None:
    """A truncated payload raises a descriptive error before reshape."""
    with pytest.raises(ValueError, match="expected 12"):
        decode_frame(b"\x00\x01", np.dtype(np.uint16), width=3, height=2)


def test_metadata_readers_ignore_malformed_json(tmp_path: Path) -> None:
    """Malformed root metadata follows the documented None contract."""
    (tmp_path / "zarr.json").write_text("{not-json", encoding="utf-8")

    assert read_omezarr_axis_names(tmp_path) is None
    assert read_omezarr_axis_scales(tmp_path) is None


def test_metadata_readers_find_hcs_descendant_image(tmp_path: Path) -> None:
    """Plate roots resolve axis metadata from their first image group."""
    (tmp_path / "zarr.json").write_text(
        json.dumps({"attributes": {"ome": {"plate": {}}}}),
        encoding="utf-8",
    )
    image_path = tmp_path / "A" / "1" / "0"
    image_path.mkdir(parents=True)
    (image_path / "zarr.json").write_text(
        json.dumps(
            {
                "attributes": {
                    "ome": {
                        "multiscales": [
                            {
                                "axes": [
                                    {"name": "y", "type": "space"},
                                    {"name": "x", "type": "space"},
                                ],
                                "datasets": [
                                    {
                                        "path": "0",
                                        "coordinateTransformations": [
                                            {
                                                "type": "scale",
                                                "scale": [0.5, 0.25],
                                            }
                                        ],
                                    }
                                ],
                            }
                        ]
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    assert read_omezarr_axis_names(tmp_path) == ("Y", "X")
    assert read_omezarr_axis_scales(tmp_path) == {"Y": 0.5, "X": 0.25}


def test_config_rejects_nonpositive_pending_limit(tmp_path: Path) -> None:
    """The out-of-order frame buffer must always have a positive bound."""
    config_path = tmp_path / "experiment.ini"
    config_path.write_text(
        "[experiment]\nname=test\n[stream]\nmax_pending_frames=0\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="max_pending_frames"):
        load_experiment_config(config_path)


def test_stream_wrapper_closes_channel_after_failure(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Buffered streaming closes its channel when the implementation raises."""
    channel = _FakeChannel()
    monkeypatch.setattr(writer, "initialize_zenapi", lambda _path: (channel, ()))

    async def fail_stream(**_kwargs: object) -> Path:
        raise RuntimeError("decode failed")

    monkeypatch.setattr(writer, "_stream_to_omezarr_connected", fail_stream)

    with pytest.raises(RuntimeError, match="decode failed"):
        asyncio.run(
            writer.stream_to_omezarr(
                "config.ini",
                "experiment",
                tmp_path,
            )
        )

    assert channel.closed


def test_programmatic_wrapper_validates_before_connecting() -> None:
    """Invalid programmatic settings fail before any ZEN API call."""
    with pytest.raises(ValueError, match="inactivity_timeout"):
        asyncio.run(
            stream_experiment(
                "experiment",
                inactivity_timeout=0,
            )
        )


class _WarmupOnlyIterator:
    """Yield one frame and fail if the benchmark requests another one."""

    def __init__(self) -> None:
        self.calls = 0
        self.closed = False

    def __aiter__(self) -> "_WarmupOnlyIterator":
        return self

    async def __anext__(self) -> SimpleNamespace:
        self.calls += 1
        if self.calls > 1:
            raise AssertionError("benchmark requested a frame past max_frames")
        return _frame_response()

    async def aclose(self) -> None:
        self.closed = True


class _StalledIterator(_WarmupOnlyIterator):
    """Yield a warm-up frame, then remain idle until cancelled."""

    async def __anext__(self) -> SimpleNamespace:
        self.calls += 1
        if self.calls == 1:
            return _frame_response()
        await asyncio.Event().wait()
        raise AssertionError("unreachable")


class _FakeStreamingService:
    """Return a supplied iterator from monitor_all_experiments."""

    iterator: _WarmupOnlyIterator

    def __init__(self, **_kwargs: object) -> None:
        pass

    def monitor_all_experiments(self, _request: object) -> _WarmupOnlyIterator:
        return self.iterator


def _run_benchmark(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    iterator: _WarmupOnlyIterator,
    *,
    duration: float | None,
    max_frames: int | None,
) -> _FakeChannel:
    channel = _FakeChannel()
    _FakeStreamingService.iterator = iterator
    monkeypatch.setattr(
        benchmark,
        "initialize_zenapi",
        lambda *_args, **_kwargs: (channel, ()),
    )
    monkeypatch.setattr(
        benchmark,
        "ExperimentStreamingServiceStub",
        _FakeStreamingService,
    )
    asyncio.run(
        benchmark.benchmark_stream(
            config_path=tmp_path / "config.ini",
            http2_window_mib=4,
            channel_index=0,
            enable_raw_data=False,
            report_interval=1.0,
            duration=duration,
            max_frames=max_frames,
            csv_path=tmp_path / "result.csv",
            plot_path=tmp_path / "result.png",
            show_plot=False,
        )
    )
    return channel


def test_benchmark_max_frames_includes_warmup(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """max_frames=1 stops immediately after the warm-up frame."""
    iterator = _WarmupOnlyIterator()

    channel = _run_benchmark(
        monkeypatch,
        tmp_path,
        iterator,
        duration=None,
        max_frames=1,
    )

    assert iterator.calls == 1
    assert iterator.closed
    assert channel.closed


def test_benchmark_duration_stops_stalled_stream(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Duration expiry cancels a receive stalled after warm-up."""
    iterator = _StalledIterator()

    channel = _run_benchmark(
        monkeypatch,
        tmp_path,
        iterator,
        duration=0.01,
        max_frames=None,
    )

    assert iterator.calls == 2
    assert iterator.closed
    assert channel.closed
