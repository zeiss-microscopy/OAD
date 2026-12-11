"""CD7 contracts with synthetic calibration and fake services; never hardware."""

import asyncio
from dataclasses import fields, replace
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock

import pytest
from grpclib.const import Status
from grpclib.exceptions import GRPCError
from zen_api.lm.hardware.v2 import ObjectiveData, ObjectiveChangerImmersionTypes as I
from zen_api.lm.live_scan.v1 import LiveScanServiceConfiguration

from zen_api_utils.cd7.profile import Cd7Profile
from zen_api_utils.cd7.session import Cd7Session
from zen_api_utils.cd7 import live_scan, procedures, motion, diagnostics
from zen_api_utils.cd7.focus import Cd7FocusTracker
from zen_api_utils.cd7.sample_carrier import CarrierUnits
from zen_api_utils.validation import AxisRange, TravelLimits, ImmersionObjectiveActive
from zen_api_utils.compatibility import ZenApiCompatibilityError


def run(coro):
    return asyncio.run(coro)


def fake_session():
    profile = Cd7Profile(
        "SYNTHETIC TEST ONLY",
        "fake gateway; not hardware calibrated",
        TravelLimits(AxisRange(0, 0.1), AxisRange(0, 0.1), AxisRange(0, 0.01)),
        CarrierUnits(thickness="um", verified_for="synthetic fixture"),
        2,
        frozenset({4}),
        0,
        AxisRange(0.0008, 0.0012),
        10e-6,
        0,
        poll_s=0.001,
        bottom_timeout_s=0.05,
    )
    pos = {"objective": 2, "optovar": 1, "z": 0.001, "x": 0.01, "y": 0.01}

    async def obj_move(req):
        pos["objective"] = req.position_index

    async def focus_move(req):
        pos["z"] = req.value

    async def stage_move(req):
        pos["x"], pos["y"] = req.x, req.y

    info = NS(
        name="plate",
        rows=8,
        columns=12,
        material="Glass",
        thickness=170.0,
        skirt=1000.0,
        refractive_index=1.52,
    )
    status = NS(
        is_experiment_running=False,
        is_acquisition_running=False,
        images_acquired_index=0,
        images_count=0,
        scenes_index=0,
        scenes_count=0,
    )
    objective = NS(
        get_position=AsyncMock(side_effect=lambda req: NS(value=pos["objective"])),
        get_objectives=AsyncMock(
            return_value=NS(
                objectives=[
                    ObjectiveData(position=2, immersion_type=I.AIR),
                    ObjectiveData(position=4, immersion_type=I.WATER),
                ]
            )
        ),
        move_to=AsyncMock(side_effect=obj_move),
    )
    optovar = NS(
        get_position=AsyncMock(side_effect=lambda req: NS(value=pos["optovar"])),
        get_optovars=AsyncMock(return_value=NS(optovars=[NS(position=1)])),
        move_to=AsyncMock(),
    )
    focus = NS(
        get_position=AsyncMock(side_effect=lambda req: NS(value=pos["z"])),
        move_to=AsyncMock(side_effect=focus_move),
    )
    stage = NS(
        get_position=AsyncMock(side_effect=lambda req: NS(x=pos["x"], y=pos["y"])),
        move_to=AsyncMock(side_effect=stage_move),
    )
    carrier = NS(
        get_info=AsyncMock(return_value=info),
        move_to_container=AsyncMock(),
        get_current_container=AsyncMock(side_effect=GRPCError(Status.NOT_FOUND)),
    )
    live = NS(
        get_configuration=AsyncMock(
            return_value=NS(
                config=LiveScanServiceConfiguration(
                    sample_holder_template="plate.czsht"
                )
            )
        ),
        eject_tray=AsyncMock(return_value=NS(notifications=["eject note"])),
        load_tray_and_prescan=AsyncMock(return_value=NS(notifications=["load note"])),
    )
    df = NS(find_surface=AsyncMock(return_value=NS(zposition=0.001)))
    return Cd7Session(
        profile,
        NS(get_status=AsyncMock(return_value=NS(status=status))),
        stage,
        focus,
        objective,
        optovar,
        carrier,
        live,
        df,
    ), pos


def test_all_current_livescan_fields_preserved_and_format_mismatch():
    assert {f.name for f in fields(live_scan.LiveScanConfiguration)} == {
        f.name for f in fields(LiveScanServiceConfiguration)
    }
    session, _ = fake_session()
    config = run(live_scan.get_live_scan_configuration(session.live_scan))
    assert "MISMATCH" in live_scan.format_live_scan_configuration(config, "other")
    assert "MISMATCH" not in live_scan.format_live_scan_configuration(config, "plate")


def test_raw_tray_deadline_and_unsupported_diagnostic():
    session, _ = fake_session()
    assert run(live_scan.eject_tray(session.live_scan, timeout_s=7)) == ["eject note"]
    assert session.live_scan.eject_tray.call_args.kwargs == {"timeout": 7}
    session.live_scan.eject_tray.side_effect = GRPCError(Status.UNIMPLEMENTED)
    with pytest.raises(ZenApiCompatibilityError, match="CD7 only"):
        run(live_scan.eject_tray(session.live_scan))
    error = GRPCError(Status.PERMISSION_DENIED)
    session.live_scan.eject_tray.side_effect = error
    with pytest.raises(GRPCError) as caught:
        run(live_scan.eject_tray(session.live_scan))
    assert caught.value is error


@pytest.mark.parametrize(
    "operation", [procedures.eject_tray, procedures.load_tray_and_prescan]
)
def test_busy_guard_sends_no_movement(operation):
    session, _ = fake_session()
    session.experiment.get_status.return_value.status.is_acquisition_running = True
    with pytest.raises(RuntimeError, match="busy"):
        run(operation(session))
    session.live_scan.eject_tray.assert_not_called()
    session.live_scan.load_tray_and_prescan.assert_not_called()
    session.objective.move_to.assert_not_called()
    session.focus.move_to.assert_not_called()


def test_immersion_guard_precedes_any_z_or_xy_move():
    session, pos = fake_session()
    pos["objective"] = 4
    with pytest.raises(ImmersionObjectiveActive):
        run(motion.move_stage_to_new_xy_position(session, 0.02, 0.02))
    session.focus.move_to.assert_not_called()
    session.stage.move_to.assert_not_called()


def test_cd7_xy_retracts_and_verifies_without_changing_general_primitive():
    session, pos = fake_session()
    tracker = Mock()
    run(
        motion.move_stage_to_new_xy_position(session, 0.02, 0.03, focus_tracker=tracker)
    )
    assert (pos["x"], pos["y"], pos["z"]) == (0.02, 0.03, 0)
    tracker.reset.assert_called_once()


def test_container_bounds_fail_before_retraction():
    session, _ = fake_session()
    with pytest.raises(ValueError):
        run(motion.move_to_container(session, 8, 0))
    session.focus.move_to.assert_not_called()


def test_eject_changes_immersion_to_configured_dry_without_separate_z_move():
    session, pos = fake_session()
    pos["objective"] = 4
    tracker = Mock()
    result = run(procedures.eject_tray(session, focus_tracker=tracker))
    assert result.notifications == ("eject note",)
    assert pos["objective"] == 2
    tracker.reset.assert_called_once()
    session.focus.move_to.assert_not_called()


def test_failed_dry_optics_prevents_eject():
    session, pos = fake_session()
    pos["objective"] = 4
    session.objective.move_to.side_effect = GRPCError(Status.PERMISSION_DENIED)
    with pytest.raises(GRPCError):
        run(procedures.eject_tray(session))
    session.live_scan.eject_tray.assert_not_called()


def test_load_waits_for_stable_bottom_and_preserves_notifications():
    session, _ = fake_session()
    valid = session.carrier.get_info.return_value
    zero = NS(**{**valid.__dict__, "thickness": 0.0})
    session.carrier.get_info.side_effect = [zero, valid, valid, valid]
    tracker = Mock()
    result = run(
        procedures.load_tray_and_prescan(
            session,
            focus_tracker=tracker,
            expected_carrier="plate",
            expected_material="Glass",
        )
    )
    assert result.bottom.thickness_m == pytest.approx(170e-6)
    assert result.optics == (2, 1)
    assert result.notifications == ("load note",)
    tracker.reset.assert_called_once()


def test_post_load_failure_reports_tray_already_accepted_and_notifications():
    session, _ = fake_session()
    with pytest.raises(procedures.Cd7WorkflowError) as caught:
        run(procedures.load_tray_and_prescan(session, expected_carrier="other"))
    assert "tray RPC accepted" in caught.value.phase
    assert caught.value.notifications == ("load note",)
    assert caught.value.__cause__ is not None


def test_bottom_wait_timeout_is_bounded():
    session, _ = fake_session()
    session.carrier.get_info.return_value.thickness = 0
    with pytest.raises(TimeoutError):
        run(
            diagnostics.wait_for_df_bottom(
                session.carrier,
                units=session.profile.carrier_units,
                timeout_s=0.01,
                poll_s=0.001,
            )
        )


def test_preflight_is_read_only_and_does_not_set_stage_motion():
    session, _ = fake_session()
    result = run(
        procedures.preflight_cd7(
            session, expected_carrier="plate", expected_material="Glass"
        )
    )
    assert result.name == "plate"
    session.stage.move_to.assert_not_called()
    session.focus.move_to.assert_not_called()
    session.live_scan.load_tray_and_prescan.assert_not_called()


def test_profile_has_no_universal_constants_and_rejects_invalid_policy():
    session, _ = fake_session()
    with pytest.raises(ValueError):
        replace(session.profile, retract_z_m=-0.1)
    with pytest.raises(ValueError):
        replace(session.profile, approach_offset_m=float("nan"))
    with pytest.raises(ValueError):
        session.profile.focus_start(None)


def test_cd7_tracker_requires_seed_after_reset_and_rejects_large_surface_jump():
    session, pos = fake_session()
    tracker = Cd7FocusTracker(session, surface_z_m=0.001)
    tracker.reset()
    with pytest.raises(ValueError, match="seed"):
        run(tracker.find_surface())
    session.definite_focus.find_surface.assert_not_called()
    tracker.seed_surface(0.001)
    session.definite_focus.find_surface.return_value = NS(zposition=0.00085)

    async def search(req):
        pos["z"] = 0.00085
        return NS(zposition=0.00085)

    session.definite_focus.find_surface.side_effect = search
    with pytest.raises(Exception, match="surface-change"):
        run(tracker.find_surface())


def test_fresh_log_evidence_and_missing_logs_are_distinct_from_live_validation(
    tmp_path,
):
    now = datetime.now(timezone.utc)
    path = tmp_path / "ZENService.log.xml"
    path.write_text(
        f'<event timestamp="{now.isoformat()}"><message>MtbBottomPropertiesChangedEvent(): material = Glass, thickness = 170000</message></event>'
    )
    result = diagnostics.read_df_bottom(
        [path],
        software_context="test gateway",
        not_before=now - timedelta(seconds=1),
        now=now,
    )
    assert result.thickness_m == pytest.approx(170e-6)
    assert (
        diagnostics.read_df_bottom(
            [path],
            software_context="test",
            not_before=now + timedelta(seconds=1),
            now=now,
        )
        is None
    )
    assert (
        diagnostics.read_df_bottom(
            [tmp_path / "missing"], software_context="test", not_before=now, now=now
        )
        is None
    )


def test_session_serializes_concurrent_tray_operations():
    session, _ = fake_session()

    async def check():
        entered, release = asyncio.Event(), asyncio.Event()

        async def load(req, **kwargs):
            entered.set()
            await release.wait()
            return NS(notifications=[])

        session.live_scan.load_tray_and_prescan.side_effect = load
        first = asyncio.create_task(
            procedures.load_tray_and_prescan(session, require_df_bottom=False)
        )
        await entered.wait()
        second = asyncio.create_task(procedures.eject_tray(session))
        await asyncio.sleep(0)
        session.live_scan.eject_tray.assert_not_called()
        release.set()
        await asyncio.gather(first, second)

    run(check())


def test_immersion_log_parser_keeps_service_event_timestamp(tmp_path):
    path = tmp_path / "ZENService.log.xml"
    path.write_text("""<event timestamp="old"><message><![CDATA[unrelated]]></message></event>
    <event timestamp="current"><message><![CDATA[ServiceRequest:
    <ServiceRequest Id="SetServiceOptions"><IsAutoImmersionEnabled>true</IsAutoImmersionEnabled>
    </ServiceRequest>]]></message></event>""")
    info = diagnostics.read_auto_immersion_settings(service_log_path=path)
    assert info.service_timestamp == "current"
    assert info.service_options == {"IsAutoImmersionEnabled": "true"}
    assert info.user_options is None
