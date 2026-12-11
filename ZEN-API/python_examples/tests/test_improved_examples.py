"""Offline behavior checks for the approved copies; never contact a ZEN gateway."""

import asyncio
import importlib
import importlib.util
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock

import pytest
from grpclib import GRPCError
from grpclib.const import Status
from zen_api.acquisition.v1beta import (
    ExperimentServiceCloneResponse,
    ExperimentServiceLoadResponse,
)
from zen_api.lm.hardware.v2 import (
    ObjectiveChangerServiceGetObjectivesResponse,
    ObjectiveData,
    OptovarData,
    OptovarServiceGetOptovarsResponse,
)
from zen_api_utils.validation import AxisRange

EXAMPLES = Path(__file__).resolve().parents[1]
SCRIPTS = [str(p.relative_to(EXAMPLES)) for p in EXAMPLES.rglob("*_improved.py")] + [
    f"cd7/workflow_improved/{name}.py"
    for name in ("cd7_workflow", "well_tasks", "workflow_config")
]


@pytest.fixture(autouse=True)
def example_path(monkeypatch):
    monkeypatch.syspath_prepend(str(EXAMPLES))


def load(name):
    path = EXAMPLES / name
    spec = importlib.util.spec_from_file_location(f"review_copy_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def connection(monkeypatch):
    events = []

    @asynccontextmanager
    async def channel(config, **kwargs):
        events.append("open")
        try:
            yield object(), []
        finally:
            events.append("closed")

    def install(module):
        monkeypatch.setattr(module, "open_zen_channel", channel)
        for name in list(vars(module)):
            if name.endswith("ServiceStub"):
                monkeypatch.setattr(module, name, Mock(return_value=object()))
        return events

    return install


@pytest.mark.parametrize("name", SCRIPTS)
def test_import_has_no_network_or_output_side_effects(name, monkeypatch):
    from zen_api_utils import misc

    connect = Mock(side_effect=AssertionError("An import must not connect"))
    monkeypatch.setattr(misc, "initialize_zenapi", connect)
    module = load(name)
    assert module.__name__
    connect.assert_not_called()


@pytest.mark.parametrize(
    "name",
    [
        "focus/zenapi_zdrive_improved.py",
        "hardware/zenapi_stage_LM_improved.py",
        "hardware/zenapi_objectivechanger_improved.py",
        "focus/zenapi_definite_focus_find_improved.py",
        "focus/zenapi_swaf_improved.py",
        "cd7/workflow_improved/cd7_workflow.py",
    ],
)
def test_missing_calibration_fails_before_connection(name, connection):
    module = load(name)
    events = connection(module) if hasattr(module, "open_zen_channel") else []
    with pytest.raises(ValueError):
        asyncio.run(module.main())
    assert events == []


@pytest.mark.parametrize("fail_move", [False, True])
def test_zdrive_returns_to_captured_start_only_after_success(
    fail_move, monkeypatch, connection
):
    module = load("focus/zenapi_zdrive_improved.py")
    events = connection(module)
    module.Z_LIMITS_M = AxisRange(0, 0.01)
    module.PAUSE_S = 0
    monkeypatch.setattr(module, "get_current_z_position", AsyncMock(return_value=0.001))
    move = AsyncMock(
        side_effect=RuntimeError("move failed") if fail_move else None,
        return_value=0.0015,
    )
    monkeypatch.setattr(module, "move_focus_to_new_z_position", move)
    if fail_move:
        with pytest.raises(RuntimeError, match="move failed"):
            asyncio.run(module.main())
        assert move.await_count == 1
    else:
        asyncio.run(module.main())
        assert [call.args[1] for call in move.await_args_list] == [0.0015, 0.001]
    assert events == ["open", "closed"]


def test_stage_rejects_later_bad_target_before_any_connection(connection):
    module = load("hardware/zenapi_stage_LM_improved.py")
    events = connection(module)
    module.X_LIMITS_M = module.Y_LIMITS_M = AxisRange(0, 0.01)
    module.TARGETS_M = [
        module.StageXYPosition(0.001, 0.001),
        module.StageXYPosition(float("nan"), 0.002),
    ]
    with pytest.raises(ValueError):
        asyncio.run(module.main())
    assert events == []


def test_objective_validates_all_slots_before_first_move(monkeypatch, connection):
    module = load("hardware/zenapi_objectivechanger_improved.py")
    events = connection(module)
    module.OBJECTIVE_SLOT, module.OPTOVAR_SLOT, module.SETTLE_S = 2, 99, 0
    objective = NS(
        get_objectives=AsyncMock(
            return_value=ObjectiveChangerServiceGetObjectivesResponse(
                objectives=[ObjectiveData(position=1), ObjectiveData(position=2)]
            )
        )
    )
    optovar = NS(
        get_optovars=AsyncMock(
            return_value=OptovarServiceGetOptovarsResponse(
                optovars=[OptovarData(position=1)]
            )
        )
    )
    monkeypatch.setattr(
        module, "ObjectiveChangerServiceStub", Mock(return_value=objective)
    )
    monkeypatch.setattr(module, "OptovarServiceStub", Mock(return_value=optovar))
    monkeypatch.setattr(
        module, "get_current_objective_and_optovar", AsyncMock(return_value=(1, 1))
    )
    move = AsyncMock()
    monkeypatch.setattr(module, "set_optics_verified", move)
    with pytest.raises(ValueError, match="Unknown optovar"):
        asyncio.run(module.main())
    move.assert_not_called()
    assert events[-1] == "closed"


def test_df_passes_bounds_and_stores_before_recall(monkeypatch, connection):
    module = load("focus/zenapi_utils_definite_focus.py")
    connection(module)
    module.START_Z_M = 0.001
    module.Z_BOUNDS_M = (0, 0.01)
    module.STORE_AND_RECALL = True
    module.DEMO_DISPLACEMENT_M = 0.0001
    find = AsyncMock(return_value=NS(z_m=0.001, attempts=1))
    recall = AsyncMock(return_value=NS(z_m=0.001, attempts=1))
    move = AsyncMock()
    monkeypatch.setattr(module, "find_surface", find)
    monkeypatch.setattr(module, "recall_focus", recall)
    monkeypatch.setattr(module, "move_focus_to_new_z_position", move)
    asyncio.run(module.main())
    assert find.await_args.kwargs["store"] is True
    assert find.await_args.kwargs["bounds"] == AxisRange(0, 0.01)
    assert move.await_args.args[1] == pytest.approx(0.0011)
    assert recall.await_args.kwargs["bounds"] == AxisRange(0, 0.01)


def swaf_setup(module, monkeypatch, connection):
    events = connection(module)
    module.FOCUS_BOUNDS_M = AxisRange(0, 0.01)
    experiment = NS(
        clone=AsyncMock(
            return_value=ExperimentServiceCloneResponse(experiment_id="edited")
        )
    )
    swaf = NS(
        get_autofocus_parameters=AsyncMock(return_value=object()),
        set_autofocus_parameters=AsyncMock(),
    )
    monkeypatch.setattr(module, "ExperimentServiceStub", Mock(return_value=experiment))
    monkeypatch.setattr(
        module, "ExperimentSwAutofocusServiceStub", Mock(return_value=swaf)
    )
    monkeypatch.setattr(module, "preflight", AsyncMock())
    load_exp = AsyncMock(return_value="template")
    monkeypatch.setattr(module, "load_experiment", load_exp)
    monkeypatch.setattr(module, "show_swaf_info_LM", Mock())
    monkeypatch.setattr(module, "get_current_z_position", AsyncMock(return_value=0.001))
    return events, swaf, load_exp


@pytest.mark.parametrize("saved", [False, True])
def test_swaf_checks_save_and_keeps_edited_id(saved, monkeypatch, connection):
    module = load("focus/zenapi_swaf_improved.py")
    events, swaf, load_exp = swaf_setup(module, monkeypatch, connection)
    monkeypatch.setattr(module, "save_experiment", AsyncMock(return_value=saved))
    run = AsyncMock(return_value=NS(z_m=0.001))
    monkeypatch.setattr(module, "run_software_autofocus", run)
    if saved:
        asyncio.run(module.main())
        assert run.await_args.args[1] == "edited"
        assert run.await_args.kwargs["bounds"] == module.FOCUS_BOUNDS_M
    else:
        with pytest.raises(RuntimeError, match="Saving"):
            asyncio.run(module.main())
        run.assert_not_called()
    assert swaf.set_autofocus_parameters.await_args.args[0].experiment_id == "edited"
    bytes(swaf.set_autofocus_parameters.await_args.args[0])
    assert load_exp.await_count == 1
    assert events[-1] == "closed"


def test_swaf_failure_reads_actual_z_and_preserves_original_error(
    monkeypatch, connection, capsys
):
    module = load("focus/zenapi_swaf_improved.py")
    swaf_setup(module, monkeypatch, connection)
    module.SAVE_CLONE = False
    monkeypatch.setattr(
        module, "get_current_z_position", AsyncMock(side_effect=[0.001, 0.002])
    )
    monkeypatch.setattr(
        module,
        "run_software_autofocus",
        AsyncMock(side_effect=RuntimeError("search failed")),
    )
    with pytest.raises(RuntimeError, match="search failed"):
        asyncio.run(module.main())
    assert "2000.000" in capsys.readouterr().out


def test_live_carrier_accepts_unknown_current_well_and_does_not_move(
    monkeypatch, connection, capsys
):
    module = load("cd7/zenapi_sample_carrier_CD7_improved.py")
    events = connection(module)
    monkeypatch.setattr(
        module,
        "get_sample_carrier_info",
        AsyncMock(return_value=NS(rows=8, columns=12)),
    )
    monkeypatch.setattr(module, "get_current_container", AsyncMock(return_value=None))
    move = AsyncMock()
    monkeypatch.setattr(module, "move_to_container", move)
    asyncio.run(module.main())
    move.assert_not_called()
    assert "unknown" in capsys.readouterr().out
    assert events == ["open", "closed"]


def test_carrier_route_checks_all_labels_before_travel():
    module = load("cd7/zenapi_sample_carrier_CD7_improved.py")
    module.WELL_LABELS = ["A1", "Z99"]
    with pytest.raises(ValueError):
        module.well_route(module.WellPlate(8, 12))


def live_config(module):
    return module.LiveScanConfiguration(
        "Plate.czsht", True, True, True, False, False, False, False, True, 1.5, "glass"
    )


@pytest.mark.parametrize(
    "changes", [{"read_barcodes": 1}, {"refractive_index": 0}, {"unknown": True}]
)
def test_live_config_validates_and_does_not_mutate_snapshot(changes):
    module = load("cd7/zenapi_sample_handling_CD7_improved.py")
    config = live_config(module)
    with pytest.raises((TypeError, ValueError)):
        module.updated_configuration(config, changes)
    assert config.read_barcodes is False
    updated = module.updated_configuration(config, {"read_barcodes": True})
    assert updated.read_barcodes is True and config.read_barcodes is False


def test_busy_preflight_blocks_livescan_set_configuration(monkeypatch):
    module = load("cd7/zenapi_sample_handling_CD7_improved.py")
    module.CONFIGURATION_CHANGES = {"read_barcodes": True}
    monkeypatch.setattr(
        module,
        "get_live_scan_configuration",
        AsyncMock(return_value=live_config(module)),
    )
    monkeypatch.setattr(
        module, "preflight", AsyncMock(side_effect=RuntimeError("busy"))
    )
    live = NS(set_configuration=AsyncMock())
    with pytest.raises(RuntimeError, match="busy"):
        asyncio.run(module.apply_configuration(object(), live))
    live.set_configuration.assert_not_called()


def test_livescan_supported_configuration_request_serializes(monkeypatch):
    module = load("cd7/zenapi_sample_handling_CD7_improved.py")
    module.CONFIGURATION_CHANGES = {"read_barcodes": True}
    monkeypatch.setattr(
        module,
        "get_live_scan_configuration",
        AsyncMock(return_value=live_config(module)),
    )
    monkeypatch.setattr(module, "preflight", AsyncMock())
    live = NS(set_configuration=AsyncMock())
    asyncio.run(module.apply_configuration(object(), live))
    request = live.set_configuration.await_args.args[0]
    assert request.config.read_barcodes is True
    assert bytes(request)


def test_extractor_reads_real_fixture_and_refuses_overwrite(tmp_path):
    module = load("experiment_files/use_czexp_extractor_improved.py")
    source = module.EXPERIMENT_FILE
    before = source.read_bytes()
    output = module.export_plan(source, tmp_path, export_czmbi=False)
    assert output.is_file()
    before_output = output.read_bytes()
    with pytest.raises(FileExistsError):
        module.export_plan(source, tmp_path, export_czmbi=False)
    assert source.read_bytes() == before
    assert output.read_bytes() == before_output


def test_extractor_handles_empty_blocks_before_creating_outputs(monkeypatch, tmp_path):
    module = load("experiment_files/use_czexp_extractor_improved.py")
    monkeypatch.setattr(
        module, "extract_plan", Mock(return_value={"acquisition_blocks": []})
    )
    with pytest.raises(ValueError, match="No acquisition block"):
        module.export_plan(module.EXPERIMENT_FILE, tmp_path / "outputs")
    assert not (tmp_path / "outputs").exists()


def configured_services(module, monkeypatch, number=2):
    xml = (Path(__file__).parent / "fixtures" / "positions.czexp").read_text(
        encoding="utf-8-sig"
    )
    experiment = NS(
        load=AsyncMock(
            return_value=ExperimentServiceLoadResponse(experiment_id="base")
        ),
        export=AsyncMock(return_value=NS(xml=xml)),
        clone=AsyncMock(
            return_value=ExperimentServiceCloneResponse(experiment_id="edited")
        ),
        save=AsyncMock(),
    )
    carrier = NS(
        # Deliberately NO get_info method: this lesson must work without live CD7 reads.
        get_configured_containers=AsyncMock(
            return_value=NS(
                configured_containers=[
                    NS(container_name=f"A{i + 1}", is_activated=True)
                    for i in range(number)
                ]
            )
        ),
        activate_containers=AsyncMock(),
        deactivate_containers=AsyncMock(),
    )
    monkeypatch.setattr(module, "save_experiment", AsyncMock(return_value=True))
    return experiment, carrier


@pytest.mark.parametrize("number", [0, 1, 2])
def test_well_activation_uses_metadata_and_same_clone_without_live_info(
    number, monkeypatch
):
    module = load("acquisition/zenapi_sample_carrier_well_activation_improved.py")
    experiment, carrier = configured_services(module, monkeypatch, number)
    if number < 2:
        with pytest.raises(ValueError, match="configured wells"):
            asyncio.run(module.configure_wells(experiment, carrier))
        carrier.deactivate_containers.assert_not_called()
    else:
        clone = asyncio.run(module.configure_wells(experiment, carrier))
        assert clone.experiment_id == "edited"
        for method in (carrier.deactivate_containers, carrier.activate_containers):
            request = method.await_args.args[0]
            assert request.experiment_id == "edited"
            assert bytes(request)
        assert carrier.activate_containers.await_args.args[0].container_names == [
            "A1",
            "A2",
        ]
    experiment.load.assert_awaited_once()


@pytest.mark.parametrize("kind", ["rectangle", "ellipse", "polygon"])
def test_guided_scan_edits_and_runs_same_clone_and_returns_actual_path(
    kind, monkeypatch, tmp_path
):
    module = load("acquisition/zenapi_guidedacq_improved.py")
    if kind == "rectangle":
        region = module.TileRegionRectangle()
        region.width = region.height = 0.001
    elif kind == "ellipse":
        region = module.TileRegionEllipse()
        region.x_diameter = region.y_diameter = 0.001
    else:
        region = module.TileRegionPolygon()
        region.polygon = [
            module.DoublePoint(x=0, y=0),
            module.DoublePoint(x=0.001, y=0),
            module.DoublePoint(x=0, y=0.001),
        ]
    region.center_x = region.center_y = 0
    region.zvalue = 0.001
    experiment = NS(
        clone=AsyncMock(
            return_value=ExperimentServiceCloneResponse(experiment_id="edited")
        )
    )
    tiles = NS(
        clear=AsyncMock(),
        add_rectangle_tile_region=AsyncMock(),
        add_ellipse_tile_region=AsyncMock(),
        add_polygon_tile_region=AsyncMock(),
    )
    load_exp = AsyncMock(return_value="base")
    run = AsyncMock(return_value=tmp_path / "zen_adjusted.czi")
    monkeypatch.setattr(module, "load_experiment", load_exp)
    monkeypatch.setattr(module, "run_experiment", run)
    path = asyncio.run(module.gca_run_detailscan("example", experiment, tiles, region))
    assert path.name == "zen_adjusted.czi"
    assert run.await_args.args[1] == "edited"
    request = getattr(tiles, f"add_{kind}_tile_region").await_args.args[0]
    assert request.experiment_id == "edited"
    assert bytes(request)
    load_exp.assert_awaited_once()


@pytest.mark.parametrize(
    "error", [RuntimeError("rpc failed"), asyncio.CancelledError()]
)
def test_guided_failure_or_cancel_stops_only_owned_id(error, monkeypatch):
    module = load("acquisition/zenapi_guidedacq_improved.py")
    monkeypatch.setattr(module, "run_experiment", AsyncMock(side_effect=error))
    stop = AsyncMock(side_effect=RuntimeError("cleanup failed"))
    monkeypatch.setattr(module, "stop_experiment", stop)
    with pytest.raises(type(error)):
        asyncio.run(module.run_owned(object(), "my-clone", "unique"))
    assert stop.await_args.args[1] == "my-clone"


def test_well_positions_validate_entire_batch_before_connection(
    monkeypatch, connection
):
    module = load("acquisition/run_experiment_well_positions_improved.py")
    events = connection(module)
    monkeypatch.setattr(
        module,
        "extract_positions",
        Mock(
            return_value=[
                NS(x=1000, y=2000, z=3000),
                NS(x=1000, y=2000, z=None),
            ]
        ),
    )
    with pytest.raises(ValueError, match="position z_um"):
        asyncio.run(module.main())
    assert events == []


def test_position_loop_preserves_nonadjacent_well_cutoff_and_collects_actual_outputs(
    monkeypatch, connection, tmp_path
):
    module = load("acquisition/run_experiment_well_positions_improved.py")
    events = connection(module)
    module.RUN_ACQUISITION = True
    module.TARGET_FOLDER = tmp_path / "collected"
    module.MAX_OBJECTS_PER_WELL = 2
    positions = [
        NS(x=1000, y=2000, z=3000, well_id=well) for well in ["A1", "B1", "A1"]
    ]
    monkeypatch.setattr(module, "extract_positions", Mock(return_value=positions))
    monkeypatch.setattr(module, "print_positions", Mock())
    monkeypatch.setattr(module, "preflight", AsyncMock())
    monkeypatch.setattr(module, "load_experiment", AsyncMock(return_value="base"))
    experiment = NS(
        get_image_output_path=AsyncMock(
            return_value=NS(image_output_path=str(tmp_path))
        ),
        clone=AsyncMock(
            return_value=ExperimentServiceCloneResponse(experiment_id="edited")
        ),
    )
    tiles = NS(clear=AsyncMock(), add_positions=AsyncMock())
    monkeypatch.setattr(module, "ExperimentServiceStub", Mock(return_value=experiment))
    monkeypatch.setattr(module, "TilesServiceStub", Mock(return_value=tiles))

    async def run(service, experiment_id, *, output_name):
        assert experiment_id == "edited"
        path = tmp_path / f"actual_{run_mock.await_count}.czi"
        path.write_bytes(b"fake CZI for ownership testing")
        return path

    run_mock = AsyncMock(side_effect=run)
    monkeypatch.setattr(module, "run_experiment", run_mock)
    monkeypatch.setattr(module, "count_czi_objects", Mock(return_value=2))
    unrelated = tmp_path / "unrelated.czi"
    unrelated.write_bytes(b"untouched")
    asyncio.run(module.main())
    assert run_mock.await_count == 2  # Third (nonadjacent) A1 position is skipped.
    assert tiles.add_positions.await_count == 2
    point = tiles.add_positions.await_args.args[0].positions[0]
    assert (point.x, point.y, point.z) == pytest.approx((0.001, 0.002, 0.003))
    assert all(
        c.args[0].experiment_id == "edited" for c in tiles.add_positions.await_args_list
    )
    assert sorted(p.name for p in module.TARGET_FOLDER.rglob("*.czi")) == [
        "actual_1.czi",
        "actual_2.czi",
    ]
    assert unrelated.read_bytes() == b"untouched"
    assert events[-1] == "closed"


def initialization_api():
    return NS(
        MicroscopeServiceGetStateRequest=object,
        MicroscopeServiceStartInitializationRequest=object,
        MicroscopeServiceGetFocusStateRequest=object,
        MicroscopeServiceGetStageStateRequest=object,
    )


@pytest.mark.parametrize(
    "status", [Status.FAILED_PRECONDITION, Status.PERMISSION_DENIED]
)
def test_initialization_preserves_unavailable_calibration_handling(status, capsys):
    module = load("hardware/zenapi_mic_initialization_improved.py")
    microscope = NS(
        get_state=AsyncMock(return_value=NS(is_initialized=True)),
        get_focus_state=AsyncMock(side_effect=GRPCError(status, "unavailable")),
        get_stage_state=AsyncMock(return_value=NS(is_calibrated=True)),
    )
    if status == Status.PERMISSION_DENIED:
        with pytest.raises(GRPCError):
            asyncio.run(module.inspect_or_initialize(microscope, initialization_api()))
        microscope.get_stage_state.assert_not_called()
    else:
        asyncio.run(module.inspect_or_initialize(microscope, initialization_api()))
        assert "Focus calibration state unavailable" in capsys.readouterr().out
        microscope.get_stage_state.assert_awaited_once()


def test_initialization_missing_optional_generated_requests_is_not_calibration_success(
    capsys,
):
    module = load("hardware/zenapi_mic_initialization_improved.py")
    microscope = NS(get_state=AsyncMock(return_value=NS(is_initialized=True)))
    api = NS(MicroscopeServiceGetStateRequest=object)
    asyncio.run(module.inspect_or_initialize(microscope, api))
    assert capsys.readouterr().out.count("unavailable in this generated API") == 2


def test_initialization_start_requires_explicit_enable_and_timeout():
    module = load("hardware/zenapi_mic_initialization_improved.py")
    microscope = NS(
        get_state=AsyncMock(return_value=NS(is_initialized=False)),
        start_initialization=AsyncMock(),
    )
    api = initialization_api()
    asyncio.run(module.inspect_or_initialize(microscope, api))
    microscope.start_initialization.assert_not_called()
    module.START_IF_UNINITIALIZED = True
    with pytest.raises(ValueError, match="TIMEOUT"):
        asyncio.run(module.inspect_or_initialize(microscope, api))
    module.INITIALIZATION_TIMEOUT_S = 120
    asyncio.run(module.inspect_or_initialize(microscope, api))
    assert microscope.start_initialization.await_args.kwargs["timeout"] == 120


def test_initialization_reports_checked_in_api_capability_before_connecting(connection):
    from zen_api.lm.hardware import v1
    from zen_api_utils.compatibility import ZenApiCompatibilityError

    module = load("hardware/zenapi_mic_initialization_improved.py")
    events = connection(module)
    if not hasattr(v1, "MicroscopeServiceStub"):
        with pytest.raises(ZenApiCompatibilityError, match="Microscope initialization"):
            asyncio.run(module.main())
        assert events == []
    else:
        assert module.microscope_api() is v1


def test_cd7_switch_preserves_optovar_and_calibrated_settle(monkeypatch):
    module = load("cd7/workflow_improved/well_tasks.py")
    session = NS(
        experiment=object(),
        objective=object(),
        optovar=object(),
        profile=NS(optics_timeout_s=30, optics_settle_s=1.5, poll_s=0.5),
    )
    monkeypatch.setattr(module, "preflight", AsyncMock())
    monkeypatch.setattr(
        module, "get_current_objective_and_optovar", AsyncMock(return_value=(4, 2))
    )
    switch = AsyncMock()
    monkeypatch.setattr(module, "set_optics_verified", switch)
    asyncio.run(module.switch_objective(session, 1))
    assert switch.await_args.args[2:] == (1, 2)
    assert switch.await_args.kwargs["settle_s"] == 1.5


def test_cd7_swaf_keeps_independent_meter_readback(monkeypatch):
    module = load("cd7/workflow_improved/well_tasks.py")
    monkeypatch.setattr(
        module, "run_software_autofocus", AsyncMock(return_value=NS(z_m=0.001))
    )
    read = AsyncMock(return_value=0.0011)
    monkeypatch.setattr(module, "get_current_z_position", read)
    assert (
        asyncio.run(
            module.run_swaf(object(), object(), "swaf", bounds=AxisRange(0, 0.01))
        )
        == 0.0011
    )
    read.assert_awaited_once()


def test_cd7_zstack_bounds_checked_before_supported_edit_rpc():
    module = load("cd7/workflow_improved/well_tasks.py")
    service = NS(modify_z_stack_center_range=AsyncMock())
    with pytest.raises(ValueError):
        asyncio.run(
            module.update_zstack_experiment(
                service, "edited", 0.009, 0.004, 0.0001, limits=AxisRange(0, 0.01)
            )
        )
    service.modify_z_stack_center_range.assert_not_called()
    asyncio.run(
        module.update_zstack_experiment(
            service, "edited", 0.005, 0.004, 0.0001, limits=AxisRange(0, 0.01)
        )
    )
    request = service.modify_z_stack_center_range.await_args.args[0]
    assert request.experiment_id == "edited" and bytes(request)


def test_cd7_acquisition_returns_actual_path_and_filename_keeps_well_identity(
    monkeypatch, tmp_path
):
    module = load("cd7/workflow_improved/well_tasks.py")
    run = AsyncMock(return_value=tmp_path / "server_adjusted.czi")
    monkeypatch.setattr(module, "run_experiment", run)
    result = asyncio.run(module.run_acquisition(object(), "edited", "A1", tmp_path))
    assert result.name == "server_adjusted.czi"
    name = run.await_args.kwargs["output_name"]
    assert "_".join(name.split("_")[:-2]) == "A1"
    assert run.await_args.args[1] == "edited"


def test_cd7_acquisition_failure_stops_owned_clone(monkeypatch, tmp_path):
    module = load("cd7/workflow_improved/well_tasks.py")
    monkeypatch.setattr(
        module, "run_experiment", AsyncMock(side_effect=RuntimeError("acquisition"))
    )
    stop = AsyncMock()
    monkeypatch.setattr(module, "stop_experiment", stop)
    with pytest.raises(RuntimeError, match="acquisition"):
        asyncio.run(module.run_acquisition(object(), "my-clone", "A1", tmp_path))
    assert stop.await_args.args[1] == "my-clone"


def test_cd7_output_readiness_timeout_and_collision_leave_originals(tmp_path):
    module = load("cd7/workflow_improved/well_tasks.py")

    async def scenario():
        missing = tmp_path / "missing.czi"
        with pytest.raises(TimeoutError):
            await module.prepare_output(
                missing,
                destination=None,
                queue=None,
                poll_s=0.001,
                settle_s=0,
                timeout_s=0.02,
            )
        source = tmp_path / "source.czi"
        source.write_bytes(b"owned")
        folder = tmp_path / "collected"
        folder.mkdir()
        target = folder / source.name
        target.write_bytes(b"old")
        with pytest.raises(FileExistsError):
            await module.prepare_output(
                source,
                destination=folder,
                queue=None,
                poll_s=0.001,
                settle_s=0,
                timeout_s=1,
            )
        assert source.read_bytes() == b"owned" and target.read_bytes() == b"old"
        target.unlink()
        queue = asyncio.Queue()
        result = await module.prepare_output(
            source,
            destination=folder,
            queue=queue,
            poll_s=0.001,
            settle_s=0,
            timeout_s=1,
        )
        assert await queue.get() == result == target
        assert not source.exists()

    asyncio.run(scenario())


def test_cd7_worker_failure_does_not_hang_queue_drain():
    module = load("cd7/workflow_improved/cd7_workflow.py")

    async def scenario():
        queue = asyncio.Queue()
        await queue.put(Path("unprocessed.czi"))

        async def fail():
            raise RuntimeError("worker died")

        worker = asyncio.create_task(fail())
        with pytest.raises(RuntimeError, match="worker died"):
            await module.drain_analysis(queue, worker, 1)
        assert not [
            task for task in asyncio.all_tasks() if task is not asyncio.current_task()
        ]

    asyncio.run(scenario())


def test_cd7_optimizer_preserves_original_algorithm():
    module = load("cd7/workflow_improved/well_tasks.py")
    original = load("cd7/workflow/well_tasks.py")
    plate = module.WellPlate(8, 12)
    wells = ["A1", "H12", "A2", "A2", "B1"]
    assert module.optimize_well_order(plate, wells) == original.optimize_well_order(
        plate, wells
    )
    assert wells == ["A1", "H12", "A2", "A2", "B1"]


def cd7_main_setup(
    module, monkeypatch, connection, tmp_path, *, run_swaf=False, analysis=False
):
    events = connection(module)
    settings = {
        "PROFILE_FILE": tmp_path / "calibration.json",
        "EXPECTED_CARRIER": "plate",
        "DRY_TRAVEL_POLICY_CONFIRMED": True,
        "EXPECTED_OPTOVAR_POSITION": 2,
        "SURFACE_SEEDS_M": {2: 0.002, 3: 0.003},
        "IMAGING_OFFSETS_M": {3: 0.0001},
        "WELLS": ["A1", "A2"],
        "RUN_SWAF": run_swaf,
        "MODIFY_ZSTACK": True,
        "CHANGE_TO_ACQ_OBJECTIVE": True,
        "OBJECTIVE_POS_ACQ": 3,
        "CHANGE_TO_SWAF_OBJECTIVE": True,
        "OBJECTIVE_POS_SWAF": 2,
        "RUN_IMAGE_ANALYSIS": analysis,
        "IMAGE_FOLDER": tmp_path / "collected",
        "USE_ZEN_OUTPUT_FOLDER_DIRECTLY": False,
    }
    for name, value in settings.items():
        monkeypatch.setattr(module.cfg, name, value)
    profile = NS(
        dry_objective_slot=1,
        limits=NS(z=AxisRange(0, 0.01)),
        motion_tolerance_m=1e-6,
        carrier_units=object(),
        focus_start=lambda value: AxisRange(0, 0.01).require(value, "surface seed"),
    )
    monkeypatch.setattr(module, "load_profile", Mock(return_value=profile))
    state = {"objective": 3}
    objective = NS(
        get_objectives=AsyncMock(
            return_value=ObjectiveChangerServiceGetObjectivesResponse(
                objectives=[ObjectiveData(position=i) for i in (1, 2, 3)]
            )
        )
    )
    monkeypatch.setattr(
        module, "ObjectiveChangerServiceStub", Mock(return_value=objective)
    )
    monkeypatch.setattr(module, "is_immersion_objective", Mock(return_value=False))

    async def ready(*args, **kwargs):
        events.append("ready")

    monkeypatch.setattr(module, "preflight_cd7", AsyncMock(side_effect=ready))
    monkeypatch.setattr(
        module,
        "get_sample_carrier_info",
        AsyncMock(return_value=NS(rows=8, columns=12)),
    )
    monkeypatch.setattr(
        module,
        "get_current_objective_and_optovar",
        AsyncMock(side_effect=lambda *args: (state["objective"], 2)),
    )

    async def switch(session, slot):
        assert "ready" in events
        events.append(("switch", slot))
        state["objective"] = slot

    monkeypatch.setattr(module, "switch_objective", AsyncMock(side_effect=switch))

    async def travel(session, plate, well, **kwargs):
        assert state["objective"] == 1  # Every guarded move is preceded by dry optics.
        events.append(("travel", well))

    monkeypatch.setattr(module, "move_to_well", AsyncMock(side_effect=travel))

    async def surface(session, *, surface_seed_m):
        events.append(("focus", state["objective"], surface_seed_m))
        return surface_seed_m

    monkeypatch.setattr(module, "find_surface", AsyncMock(side_effect=surface))
    monkeypatch.setattr(module, "run_swaf", AsyncMock(return_value=0.0022))
    monkeypatch.setattr(module, "move_focus_to_new_z_position", AsyncMock())
    monkeypatch.setattr(module, "load_experiment", AsyncMock(return_value="base"))
    monkeypatch.setattr(
        module, "clone_acquisition_experiment", AsyncMock(return_value="edited")
    )
    monkeypatch.setattr(
        module, "get_image_output_folder", AsyncMock(return_value=tmp_path)
    )
    monkeypatch.setattr(module, "update_zstack_experiment", AsyncMock())

    async def acquire(service, experiment_id, well, folder, **kwargs):
        assert experiment_id == "edited" and state["objective"] == 3
        await asyncio.sleep(0)  # Let background tasks run between fake acquisitions.
        return tmp_path / f"zen_adjusted_{well}.czi"

    monkeypatch.setattr(module, "run_acquisition", AsyncMock(side_effect=acquire))

    async def collect(path, *, queue, **kwargs):
        events.append(("collected", path.name))
        if queue is not None:
            await queue.put(path)
        return path

    monkeypatch.setattr(module, "prepare_output", AsyncMock(side_effect=collect))
    return events


@pytest.mark.parametrize("run_swaf", [False, True])
def test_cd7_coupled_sequence_reseeds_and_updates_clone_without_stale_focus(
    run_swaf, monkeypatch, connection, tmp_path
):
    module = load("cd7/workflow_improved/cd7_workflow.py")
    events = cd7_main_setup(
        module, monkeypatch, connection, tmp_path, run_swaf=run_swaf
    )
    asyncio.run(module.main())
    assert module.clone_acquisition_experiment.await_count == 1
    assert module.update_zstack_experiment.await_count == 2
    for call in module.update_zstack_experiment.await_args_list:
        assert call.args[1] == "edited"
        assert call.args[2] == pytest.approx(
            0.0031
        )  # Acquisition DF + its calibrated offset.
    seeds = [
        event[1:]
        for event in events
        if isinstance(event, tuple) and event[0] == "focus"
    ]
    assert seeds == ([(2, 0.002), (3, 0.003)] * 2 if run_swaf else [(3, 0.003)] * 2)
    assert module.run_swaf.await_count == (2 if run_swaf else 0)
    assert events[-1] == "closed"


def test_cd7_failure_cancels_background_collection_and_closes_connection(
    monkeypatch, connection, tmp_path
):
    module = load("cd7/workflow_improved/cd7_workflow.py")
    events = cd7_main_setup(module, monkeypatch, connection, tmp_path)

    async def acquire(service, experiment_id, well, folder, **kwargs):
        await asyncio.sleep(0)
        if well == "A2":
            raise RuntimeError("second acquisition failed")
        return tmp_path / "first.czi"

    async def pending_collection(*args, **kwargs):
        try:
            await asyncio.Event().wait()
        finally:
            events.append("collection cancelled")

    monkeypatch.setattr(module, "run_acquisition", AsyncMock(side_effect=acquire))
    monkeypatch.setattr(
        module, "prepare_output", AsyncMock(side_effect=pending_collection)
    )

    async def scenario():
        with pytest.raises(RuntimeError, match="second acquisition"):
            await module.main()
        assert not [
            task for task in asyncio.all_tasks() if task is not asyncio.current_task()
        ]

    asyncio.run(scenario())
    assert "collection cancelled" in events
    assert events[-1] == "closed"


def test_cd7_analysis_overlaps_and_csv_uses_owned_well_mapping(
    monkeypatch, connection, tmp_path
):
    import csv

    module = load("cd7/workflow_improved/cd7_workflow.py")
    events = cd7_main_setup(module, monkeypatch, connection, tmp_path, analysis=True)

    async def analysis(path, **kwargs):
        events.append(("analysed", path.name))
        return [42]

    # Exercise the shared worker with a fake analysis boundary. Basename
    # guesses still need reconciliation with the owned file-to-well mapping.
    from python_examples.cd7.common import analysis_queue

    monkeypatch.setattr(analysis_queue, "run_analysis", analysis)

    async def scenario():
        await module.main()
        assert not [
            task for task in asyncio.all_tasks() if task is not asyncio.current_task()
        ]

    asyncio.run(scenario())
    (csv_path,) = (tmp_path / "collected").rglob("*.csv")
    with csv_path.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert [row["well_id"] for row in rows] == ["A1", "A2"]
    assert [row["object_count"] for row in rows] == ["42", "42"]
    assert events.index(("analysed", "zen_adjusted_A1.czi")) < events.index(
        ("collected", "zen_adjusted_A2.czi")
    )
