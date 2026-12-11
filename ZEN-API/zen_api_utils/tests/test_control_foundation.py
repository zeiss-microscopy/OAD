"""Offline control tests using real generated messages and fake service boundaries."""

import asyncio
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock

import pytest
from grpclib.const import Cardinality, Status
from grpclib.exceptions import GRPCError

from zen_api_utils.validation import AxisRange, TravelLimits, finite, integer
from zen_api_utils.misc import RpcTimeoutPolicy
from zen_api_utils.cd7.sample_carrier import (
    CarrierUnits,
    CarrierBottom,
    get_sample_carrier_info,
    get_current_container,
    move_to_container,
)


def run(coro):
    return asyncio.run(coro)


@pytest.mark.parametrize("value", [True, False, float("nan"), float("inf"), "1"])
def test_invalid_coordinates(value):
    with pytest.raises(ValueError):
        finite(value, "coordinate")


@pytest.mark.parametrize("value", [True, -1, 1.5, float("nan")])
def test_invalid_indices(value):
    with pytest.raises(ValueError):
        integer(value, "index")


def test_limits_are_explicit_and_validate_both_axes():
    limits = TravelLimits(AxisRange(-1, 1), AxisRange(0, 2), AxisRange(-2, 3))
    limits.require_xy(-0.2, 1)
    with pytest.raises(ValueError):
        limits.require_xy(0, -1)
    with pytest.raises(ValueError):
        AxisRange(2, 1)


def test_deadline_policy_streams_and_explicit_unlimited():
    route = (
        "/zen_api.acquisition.v1beta.ExperimentStreamingService/MonitorAllExperiments"
    )
    policy = RpcTimeoutPolicy(overrides={"/Read": None})
    assert policy.timeout_for(route, Cardinality.UNARY_STREAM) is None
    assert policy.timeout_for("/Service/MoveTo", Cardinality.UNARY_UNARY) == 300
    assert policy.timeout_for("/Service/GetInfo", Cardinality.UNARY_UNARY) == 60
    assert policy.timeout_for("/Service/RunExperiment", Cardinality.UNARY_UNARY) is None
    assert policy.timeout_for("/Read", Cardinality.UNARY_UNARY) is None
    with pytest.raises(ValueError):
        RpcTimeoutPolicy(move_s=float("nan"))


def test_channel_policy_honors_explicit_timeouts_deadlines_and_grpc_config(monkeypatch):
    from grpclib.client import Channel
    from zen_api_utils.misc import _PolicyChannel

    calls = []
    monkeypatch.setattr(Channel, "request", lambda self, *a, **kw: calls.append(kw))

    async def check():
        channel = _PolicyChannel(timeout_policy=RpcTimeoutPolicy())
        try:
            for kwargs in ({}, {"timeout": 9}, {"deadline": "explicit"}):
                channel.request(
                    "/S/MoveTo", Cardinality.UNARY_UNARY, object, object, **kwargs
                )
        finally:
            channel.close()

    run(check())
    assert [c["timeout"] for c in calls] == [300, 9, None]
    assert calls[-1]["deadline"] == "explicit"


def test_initialize_preserves_transport_and_default_channel(monkeypatch, tmp_path):
    from zen_api_utils import misc

    config = tmp_path / "config.ini"
    config.write_text(
        "[api]\nhost=localhost\nport=5002\ncert_file=ca.pem\ncontrol-token=test-only\n"
    )
    channel = Mock()
    monkeypatch.setattr(misc, "Channel", channel)
    context = Mock()
    monkeypatch.setattr(misc.ssl, "SSLContext", lambda *a: context)
    transport = object()
    result, metadata = misc.initialize_zenapi(config, transport)
    assert result is channel.return_value
    assert channel.call_args.kwargs["config"] is transport
    context.load_verify_locations.assert_called_once_with(
        cafile=str(tmp_path / "ca.pem")
    )
    assert metadata == [("control-token", "test-only")]


def test_channel_is_closed_on_cancel(monkeypatch):
    from zen_api_utils import misc

    channel = Mock()
    monkeypatch.setattr(misc, "initialize_zenapi", lambda *a, **kw: (channel, []))

    async def cancel():
        async with misc.open_zen_channel():
            raise asyncio.CancelledError()

    with pytest.raises(asyncio.CancelledError):
        run(cancel())
    channel.close.assert_called_once()


def carrier_service(**kwargs):
    info = NS(
        name="plate",
        rows=8,
        columns=12,
        material="Glass",
        thickness=170.0,
        skirt=1000.0,
        refractive_index=1.52,
    )
    return NS(get_info=AsyncMock(return_value=info), **kwargs)


def test_carrier_keeps_unknown_units_and_explicit_override():
    service = carrier_service()
    raw = run(get_sample_carrier_info(service))
    assert raw.thickness_raw == 170
    assert raw.thickness_m is None
    with pytest.raises(ValueError, match="not been verified"):
        CarrierBottom.from_info(raw)
    units = CarrierUnits(thickness="um", verified_for="instrument A / gateway test")
    info = run(get_sample_carrier_info(service, units=units))
    assert CarrierBottom.from_info(info).thickness_m == pytest.approx(170e-6)
    assert info.skirt_m is None
    with pytest.raises(ValueError):
        CarrierUnits(thickness="um")


def test_current_container_not_found_is_unknown_other_errors_propagate():
    service = NS(
        get_current_container=AsyncMock(side_effect=GRPCError(Status.NOT_FOUND))
    )
    assert run(get_current_container(service)) is None
    service.get_current_container.side_effect = GRPCError(Status.PERMISSION_DENIED)
    with pytest.raises(GRPCError):
        run(get_current_container(service))


def test_container_bounds_checked_before_move():
    service = carrier_service(move_to_container=AsyncMock())
    for row, col in [(8, 0), (0, 12), (-1, 0), (True, 0)]:
        with pytest.raises(ValueError):
            run(move_to_container(service, row, col))
    service.move_to_container.assert_not_called()
    run(move_to_container(service, 1, 2))
    req = service.move_to_container.call_args.args[0]
    assert (req.row_index, req.column_index) == (1, 2)


def test_new_focus_checks_success_and_never_replays_errors():
    from zen_api_utils.focus import move_focus_to_new_z_position

    service = NS(
        move_to=AsyncMock(), get_position=AsyncMock(return_value=NS(value=0.001))
    )
    assert run(move_focus_to_new_z_position(service, 0.001)) == 0.001
    with pytest.raises(RuntimeError, match="readback"):
        run(move_focus_to_new_z_position(service, 0.002))
    error = GRPCError(Status.PERMISSION_DENIED)
    service.move_to.side_effect = error
    with pytest.raises(GRPCError) as caught:
        run(move_focus_to_new_z_position(service, 0.001, recoverable=lambda e: False))
    assert caught.value is error
    assert service.move_to.call_count == 3


def test_stage_default_preserved_and_optional_arrival_check():
    from zen_api_utils.stage import StageXYPosition, move_to_stageXY_position_simple

    service = NS(
        move_to=AsyncMock(), get_position=AsyncMock(return_value=NS(x=0.1, y=0.2))
    )
    assert (
        run(move_to_stageXY_position_simple(service, StageXYPosition(0.1, 0.2))) is None
    )
    service.get_position.assert_not_called()
    run(
        move_to_stageXY_position_simple(
            service, StageXYPosition(0.1, 0.2), tolerance_m=1e-6
        )
    )
    with pytest.raises(RuntimeError):
        run(
            move_to_stageXY_position_simple(
                service, StageXYPosition(0.2, 0.2), tolerance_m=1e-6
            )
        )


def test_speed_and_acceleration_remain_independent():
    from zen_api_utils.stage import StageMotionError, set_stage_motion

    service = NS(
        set_acceleration=AsyncMock(),
        get_acceleration=AsyncMock(return_value=NS(x=40.0, y=40.0)),
        set_speed=AsyncMock(
            side_effect=GRPCError(
                Status.FAILED_PRECONDITION, "parameter is not supported"
            )
        ),
        get_speed=AsyncMock(),
    )
    with pytest.raises(StageMotionError) as caught:
        run(set_stage_motion(service, speed_percent=20, acceleration_percent=40))
    assert caught.value.result.acceleration.satisfied
    assert not caught.value.result.speed.satisfied
    assert run(
        set_stage_motion(service, 20, 40, allow_partial=True)
    ).acceleration.satisfied
    assert run(set_stage_motion(service)).satisfied
    service.set_speed.side_effect = GRPCError(Status.PERMISSION_DENIED)
    with pytest.raises(GRPCError):
        run(set_stage_motion(service, 20, allow_partial=True))


def test_all_motion_arguments_validated_before_any_setting():
    from zen_api_utils.stage import set_stage_motion

    service = NS(set_acceleration=AsyncMock())
    with pytest.raises(ValueError):
        run(set_stage_motion(service, float("nan"), 40))
    service.set_acceleration.assert_not_called()


def test_objective_inventory_required_and_unknown_immersion_is_conservative():
    from zen_api.lm.hardware.v2 import (
        ObjectiveData,
        ObjectiveChangerImmersionTypes as I,
    )
    from zen_api_utils.objective import require_objective, is_immersion_objective

    obj = ObjectiveData(position=2, immersion_type=I.AIR)
    assert require_objective(NS(objectives=[obj]), 2) is obj
    with pytest.raises(ValueError):
        require_objective(NS(objectives=[obj]), 4)
    assert not is_immersion_objective(obj)
    assert is_immersion_objective(ObjectiveData())


def test_readonly_template_insert_identity_and_meter_adapter():
    from zen_api_utils.extract_czexp_plan import (
        carrier_template_from_xml,
        positions_from_plan,
        extract_plan_xml,
    )
    from zen_api_utils.sample_carrier import check_sample_carrier
    from zen_api_utils.stage import acquisition_position_to_stage

    xml = """<HardwareExperiment><ExperimentBlocks><AcquisitionBlock><SubDimensionSetups>
    <RegionsSetup IsActivated="true"><SampleHolder><Template Name="Slide.czsht">
    <ShapeRows>1</ShapeRows><ShapeColumns>1</ShapeColumns><BottomMaterial>Glass</BottomMaterial>
    <BottomThickness>170</BottomThickness><InsertType>PartOfInsert</InsertType><BoundsSize>1000,2000</BoundsSize>
    </Template><SingleTileRegions><SingleTileRegion><X>1000</X><Y>2000</Y></SingleTileRegion></SingleTileRegions>
    </SampleHolder></RegionsSetup></SubDimensionSetups></AcquisitionBlock></ExperimentBlocks></HardwareExperiment>"""
    template = carrier_template_from_xml(xml)
    assert template.bottom_thickness_m == pytest.approx(170e-6)
    assert template.bounds_size_m == (0.001, 0.002)
    assert check_sample_carrier(template, expected_carrier="insert")[0] is None
    assert check_sample_carrier(template, expected_slide="Slide")[0] is True
    position = positions_from_plan(extract_plan_xml(xml))[0]
    with pytest.raises(ValueError):
        acquisition_position_to_stage(position)
    converted = acquisition_position_to_stage(position, preserve_missing_z=True)
    assert (converted.x_meter, converted.y_meter, converted.z_meter) == (
        0.001,
        0.002,
        None,
    )


def test_general_preflight_needs_no_cd7_carrier_or_loaded_experiment():
    from zen_api_utils.preflight import preflight, PreflightFailed

    service = NS(
        get_status=AsyncMock(side_effect=GRPCError(Status.FAILED_PRECONDITION))
    )
    assert run(preflight(service)).idle
    assert service.get_status.call_args.args[0].experiment_id == ""
    service.get_status.side_effect = None
    service.get_status.return_value = NS(
        status=NS(
            is_experiment_running=True,
            is_acquisition_running=False,
            images_acquired_index=0,
            images_count=1,
            scenes_index=0,
            scenes_count=1,
        )
    )
    with pytest.raises(PreflightFailed):
        run(preflight(service))


def test_readonly_carrier_template_fallback_excludes_embedded_experiment():
    from zen_api_utils.extract_czexp_plan import carrier_template_from_xml

    xml = """<HardwareExperiment><ExperimentBlocks><AcquisitionBlock><HelperSetups>
    <ScanAreaSampleHolderInfo><Template Name="own.czsht"><BottomThickness>170</BottomThickness></Template></ScanAreaSampleHolderInfo>
    <Experiment><ScanAreaSampleHolderInfo><Template Name="embedded.czsht"/></ScanAreaSampleHolderInfo></Experiment>
    </HelperSetups></AcquisitionBlock></ExperimentBlocks></HardwareExperiment>"""
    assert carrier_template_from_xml(xml).name == "own"
