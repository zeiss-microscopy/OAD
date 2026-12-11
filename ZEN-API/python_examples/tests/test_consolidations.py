"""Behavioral checks for R09–R15; no hardware, GUI rendering or real acquisitions."""

import asyncio
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock

import numpy as np
import pytest
from zen_api.acquisition.v1beta import PixelType
from zen_api_utils.sample_carrier import WellPlate
from zen_api_utils.streaming import frames, metrics
from zen_api_utils.validation import AxisRange

from python_examples.shared import image_geometry, image_processing
from python_examples.shared.paths import EXAMPLES_DIR


def test_df_comparison_entry_forwards_settings_to_one_recipe(monkeypatch):
    from python_examples.focus import zenapi_definite_focus_find_improved as entry
    from python_examples.focus import zenapi_utils_definite_focus as recipe

    assert entry.run_example is recipe.run_example
    run = AsyncMock()
    monkeypatch.setattr(entry, "run_example", run)
    monkeypatch.setattr(entry, "START_Z_M", 0.001)
    monkeypatch.setattr(entry, "SURFACE_WINDOW_M", AxisRange(0, 0.002))
    monkeypatch.setattr(entry, "DEMO_DISPLACEMENT_M", 0.0001)
    asyncio.run(entry.main())
    assert run.await_args.kwargs == dict(
        start_z_m=0.001,
        bounds=AxisRange(0, 0.002),
        store_and_recall=True,
        demo_displacement_m=0.0001,
    )


def test_df_displacement_without_store_fails_before_connecting(monkeypatch):
    from python_examples.focus import zenapi_utils_definite_focus as recipe

    connect = AsyncMock(side_effect=AssertionError("must not connect"))
    monkeypatch.setattr(recipe, "open_zen_channel", connect)
    with pytest.raises(ValueError, match="requires store_and_recall"):
        asyncio.run(
            recipe.run_example(
                "config.ini",
                start_z_m=0.001,
                bounds=AxisRange(0, 0.002),
                demo_displacement_m=0.0001,
                store_and_recall=False,
            )
        )
    connect.assert_not_called()


def test_cd7_optimizer_is_shared_and_preserves_stable_duplicate_order():
    from python_examples.cd7.common.well_order import optimize_well_order
    from python_examples.cd7.workflow import well_tasks as original
    from python_examples.cd7.workflow_improved import well_tasks as improved

    assert (
        original.optimize_well_order
        is improved.optimize_well_order
        is optimize_well_order
    )
    source = ["B2", "A2", "B1", "A2"]
    assert optimize_well_order(WellPlate(8, 12), source) == ["B2", "A2", "A2", "B1"]
    assert source == ["B2", "A2", "B1", "A2"]


def test_cd7_compatibility_paths_export_common_functions():
    from python_examples.cd7.common import analysis_queue, image_analysis
    from python_examples.cd7.workflow import analysis_queue as old_queue
    from python_examples.cd7.workflow import image_analysis as old_analysis

    assert old_queue.analysis_worker is analysis_queue.analysis_worker
    assert old_queue.wait_for_file_ready is analysis_queue.wait_for_file_ready
    assert old_analysis.run_analysis is image_analysis.run_analysis


def test_geometry_preserves_positional_legacy_keyword_and_vector_calls():
    from python_examples.image_analysis import segment_objects as legacy
    from python_examples.shared import processing_tools as shared

    args = dict(
        image_stageX=100,
        image_stageY=200,
        sizeX=10,
        sizeY=20,
        scale=2,
        xstart=1,
        ystart=2,
        bbox_width=4,
        bbox_height=6,
    )
    assert image_geometry.bbox2stageXY(**args) == (96, 190)
    assert legacy.bbox2stageXY(*args.values()) == (96, 190)
    assert shared.bbox2stageXY(**args) == (96, 190)
    args["xstart"] = np.array([1, 2])
    x, y = shared.bbox2stageXY(**args)
    np.testing.assert_array_equal(x, [96, 98])
    assert y == 190
    assert shared.xy2stageXY is image_geometry.xy2stageXY


@pytest.mark.parametrize(
    "method",
    ["global_otsu", "local_otsu", "triangle", "value_based", "legacy_fallback"],
)
def test_threshold_adapters_preserve_pixel_comparisons(method):
    from skimage.filters import rank, threshold_otsu, threshold_triangle
    from skimage.morphology import disk

    from python_examples.image_analysis import segment_objects as legacy

    image = np.array(
        [[0, 0, 10, 30], [5, 50, 50, 150], [1, 50, 100, 250]], dtype=np.uint8
    )
    threshold = (
        threshold_otsu(image)
        if method == "global_otsu"
        else rank.otsu(image, disk(1))
        if method == "local_otsu"
        else 50
        if method == "value_based"
        else threshold_triangle(image)
    )
    expected = image >= threshold
    assert legacy.autoThresholding is image_processing.autoThresholding
    np.testing.assert_array_equal(
        legacy.autoThresholding(image, method=method, radius=1, value=50), expected
    )


def test_array_processor_retains_state_mutation_and_validation():
    from python_examples.shared.processing_tools import ArrayProcessor

    image = np.array([[0, 50], [50, 100]], dtype=np.uint8)
    processor = ArrayProcessor(image.copy())
    expected = np.array([[False, True], [True, True]])
    np.testing.assert_array_equal(processor.apply_threshold(50), expected)
    np.testing.assert_array_equal(processor.array, expected)
    with pytest.raises(ValueError):
        ArrayProcessor(image).apply_threshold(-1)
    # The separate legacy function historically accepts negative thresholds.
    np.testing.assert_array_equal(
        image_processing.autoThresholding(image, method="value_based", value=-1), True
    )


@pytest.mark.parametrize(
    ("elem", "light"),
    [("disk", False), ("disk", True), ("ball", False), ("ball", True)],
)
def test_background_adapters_preserve_values_and_dtypes(elem, light):
    from skimage.morphology import ball, black_tophat, disk, white_tophat

    from python_examples.image_analysis import segment_objects as legacy
    from python_examples.shared.processing_tools import ArrayProcessor

    shape = (5, 6) if elem == "disk" else (4, 5, 6)
    image = np.arange(np.prod(shape), dtype=np.uint8).reshape(shape)
    footprint = disk(1) if elem == "disk" else ball(1)
    expected = (
        black_tophat(image, footprint) if light else white_tophat(image, footprint)
    )
    for actual in (
        legacy.subtract_background(image, elem, 1, light),
        ArrayProcessor.subtract_background(image, elem, 1, light),
    ):
        np.testing.assert_array_equal(actual, expected)
        assert actual.dtype == image.dtype
    with pytest.raises(ValueError):
        ArrayProcessor.subtract_background(image, elem, 0, light)


def test_job_helper_is_only_a_compatibility_export_and_validates_before_updates():
    from python_examples.zencore_jobs import zenapi_workflow_tools as old
    from zen_api_utils import workflow

    assert old.run_job is workflow.run_job
    for name in old.__all__:
        assert getattr(old, name) is getattr(workflow, name)
    service = NS(load_job_template=AsyncMock(), run_job=AsyncMock())
    resources = NS(
        get_available_resources=AsyncMock(return_value=NS(resources=["exposure"])),
        set_integer_value=AsyncMock(),
    )
    with pytest.raises(ValueError, match="unknown"):
        asyncio.run(
            old.run_job(
                service,
                "template",
                resources,
                parameters={"exposure": 10, "unknown": 20},
            )
        )
    resources.set_integer_value.assert_not_called()
    service.run_job.assert_not_called()
    service.load_job_template.assert_awaited_once()


@pytest.mark.parametrize(
    "pixel_type", [PixelType.GRAY8, PixelType.GRAY16, PixelType.BGR24, PixelType.BGR48]
)
def test_benchmark_uses_shared_decoder_without_copying_payload(pixel_type):
    from python_examples.streaming import zenapi_streaming_benchmark as benchmark

    dtype, components = frames.PIXEL_FORMATS[pixel_type]
    pixels = np.arange(6 * components, dtype=dtype)
    payload = pixels.tobytes()
    decoded = benchmark.reshape_frame(payload, 3, 2, pixel_type)
    assert decoded.shape == ((2, 3) if components == 1 else (2, 3, components))
    np.testing.assert_array_equal(decoded.ravel(), pixels)
    assert np.shares_memory(decoded, np.frombuffer(payload, dtype=np.uint8))
    assert not decoded.flags.writeable
    assert benchmark.calculate_interval is metrics.calculate_interval
    assert benchmark.IntervalResult is metrics.IntervalResult
    with pytest.raises(ValueError):
        benchmark.reshape_frame(payload[:-1], 3, 2, pixel_type)


def test_decoder_and_metrics_tests_can_import_without_any_qt(tmp_path):
    code = """import builtins, importlib.util, sys
original = builtins.__import__
def no_qt(name, *args, **kwargs):
    if name.split('.')[0] in ('pyqtgraph','qasync','PyQt5','PyQt6','PySide2','PySide6'):
        raise AssertionError('GUI import: ' + name)
    return original(name, *args, **kwargs)
builtins.__import__ = no_qt
spec = importlib.util.spec_from_file_location('pure_pixel_checks', sys.argv[1])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
module.test_decode_frame_preserves_row_major_orientation()
module.test_decode_frame_rejects_wrong_payload_size()
"""
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(str(Path(p).resolve()) for p in sys.path if p)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            code,
            str(EXAMPLES_DIR / "tests/test_pixel_stream_safety.py"),
        ],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("method", ["otsu", "triangle"])
def test_array_processor_automatic_threshold_keeps_input_state(method):
    from skimage.filters import threshold_otsu, threshold_triangle

    from python_examples.shared.processing_tools import ArrayProcessor

    image = np.array([[0, 0, 1, 5], [10, 40, 50, 200]], dtype=np.uint8)
    processor = ArrayProcessor(image)
    operation = (
        processor.apply_otsu_threshold
        if method == "otsu"
        else processor.apply_triangle_threshold
    )
    threshold = threshold_otsu(image) if method == "otsu" else threshold_triangle(image)
    np.testing.assert_array_equal(operation(), image >= threshold)
    assert processor.array is image
