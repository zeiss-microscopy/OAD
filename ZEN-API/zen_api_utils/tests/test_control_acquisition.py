"""Offline acquisition/focus contracts; no gateway or microscope is contacted."""

import asyncio
from pathlib import Path, PureWindowsPath
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock

import pytest
from grpclib.const import Status
from grpclib.exceptions import GRPCError

from zen_api_utils import experiment
from zen_api_utils.definite_focus import (
    FocusResult,
    FocusSearchFailed,
    DefiniteFocusTracker,
    DefiniteFocusFault,
    CarrierChanged,
    find_surface,
)
from zen_api_utils.validation import AxisRange


def run(coro):
    return asyncio.run(coro)


def acquisition_service(tmp_path):
    source = tmp_path / "server"
    source.mkdir()

    async def acquire(req):
        (source / f"{req.output_name}.czi").write_bytes(b"owned image pixels")
        return NS(output_name=req.output_name)

    return NS(
        load=AsyncMock(return_value=NS(experiment_id="owned-id")),
        export=AsyncMock(
            return_value=NS(
                xml="<HardwareExperiment><ExperimentBlocks><AcquisitionBlock /></ExperimentBlocks></HardwareExperiment>"
            )
        ),
        get_image_output_path=AsyncMock(
            return_value=NS(image_output_path=r"C:\ZEN\Output")
        ),
        run_experiment=AsyncMock(side_effect=acquire),
    ), source


def test_remote_path_uses_load_without_local_exists():
    service = NS(load=AsyncMock(return_value=NS(experiment_id="remote-id")))
    assert (
        run(
            experiment.load_experiment_from_path(
                service, r"C:\not-mounted\experiment.CZEXP"
            )
        )
        == "remote-id"
    )
    assert (
        service.load.call_args.args[0].experiment_name == r"C:\not-mounted\experiment"
    )


def test_single_czi_collects_only_owned_file(tmp_path):
    service, source = acquisition_service(tmp_path)
    other = source / "unrelated.czi"
    other.write_bytes(b"keep")
    result = run(
        experiment.run_experiment_from_path(
            service,
            r"C:\Experiments\one.czexp",
            output_name="shot",
            destination=tmp_path / "collected",
            server_path_resolver=lambda p: source / PureWindowsPath(p).name,
            remove_source=True,
        )
    )
    assert result.experiment_id == "owned-id"
    assert result.local_image_path.read_bytes() == b"owned image pixels"
    assert result.server_image_path.startswith("C:\\ZEN\\Output\\shot_")
    assert other.read_bytes() == b"keep"
    assert list(source.glob("*.czi")) == [other]


def test_remote_run_returns_server_path_without_claiming_local_result(tmp_path):
    service, _ = acquisition_service(tmp_path)
    result = run(
        experiment.run_experiment_from_path(service, r"C:\Experiments\one.czexp")
    )
    assert result.local_image_path is None
    assert "\\" in result.server_image_path


def test_collection_never_overwrites_and_retains_source_on_failure(tmp_path):
    source, target = tmp_path / "owned.czi", tmp_path / "existing.czi"
    source.write_bytes(b"owned")
    target.write_bytes(b"existing")
    with pytest.raises(FileExistsError):
        experiment._collect_owned_file(source, target, remove_source=True)
    assert source.read_bytes() == b"owned"
    assert target.read_bytes() == b"existing"


def test_collection_requires_resolver_before_loading(tmp_path):
    service, _ = acquisition_service(tmp_path)
    with pytest.raises(ValueError):
        run(
            experiment.run_experiment_from_path(
                service, "one.czexp", destination=tmp_path
            )
        )
    service.load.assert_not_called()


def test_split_acquisition_rejected_before_run(tmp_path, monkeypatch):
    from zen_api_utils import experiment_acquisition

    service, _ = acquisition_service(tmp_path)
    monkeypatch.setattr(
        experiment_acquisition,
        "query_experiment_acquisition",
        AsyncMock(return_value=NS(split_scenes_in_separate_files=True)),
    )
    with pytest.raises(ValueError, match="split-scene"):
        run(experiment.run_experiment_from_path(service, "one.czexp"))
    service.run_experiment.assert_not_called()


@pytest.mark.parametrize(
    "name", ["../escape", r"..\escape", "CON", "trailing.", "bad:name", "", True]
)
def test_output_name_validation(name):
    with pytest.raises(ValueError):
        experiment._czi_basename(name)


def test_original_run_returns_path_and_optional_name():
    service = NS(
        get_image_output_path=AsyncMock(return_value=NS(image_output_path="/output")),
        run_experiment=AsyncMock(return_value=NS(output_name="result")),
    )
    assert run(experiment.run_experiment(service, "id")) == Path("/output/result.czi")
    assert service.run_experiment.call_args.args[0].output_name == ""
    run(experiment.run_experiment(service, "id", output_name="chosen.czi"))
    assert service.run_experiment.call_args.args[0].output_name == "chosen"


def test_idle_status_and_stop_ownership():
    service = NS(
        get_status=AsyncMock(side_effect=GRPCError(Status.FAILED_PRECONDITION)),
        stop=AsyncMock(),
    )
    assert run(experiment.get_running_experiment_status(service)) is None
    with pytest.raises(GRPCError):
        run(experiment.get_running_experiment_status(service, "owned"))
    with pytest.raises(ValueError):
        run(experiment.stop_experiment(service, ""))
    service.stop.assert_not_called()
    run(experiment.stop_experiment(service, "owned"))
    assert service.stop.call_args.args[0].experiment_id == "owned"


def test_stop_wait_is_bounded_and_preserves_id():
    status = NS(
        is_experiment_running=True,
        is_acquisition_running=True,
        images_acquired_index=0,
        images_count=1,
        scenes_index=0,
        scenes_count=1,
    )
    service = NS(stop=AsyncMock(), get_status=AsyncMock(return_value=NS(status=status)))
    with pytest.raises(TimeoutError):
        run(experiment.stop_experiment(service, "owned", wait_s=0.01, poll_s=0.001))
    assert all(
        call.args[0].experiment_id == "owned"
        for call in service.get_status.call_args_list
    )


def test_df_store_after_success_only_and_unknown_errors_propagate():
    service = NS(
        find_surface=AsyncMock(return_value=NS(zposition=0.001)),
        store_focus=AsyncMock(),
    )
    focus = NS(get_position=AsyncMock(return_value=NS(value=0.001)))
    assert run(
        find_surface(service, focus, store=True, bounds=AxisRange(0.0009, 0.0011))
    ) == FocusResult(0.001, 1)
    service.store_focus.assert_awaited_once()
    error = GRPCError(Status.PERMISSION_DENIED)
    service.find_surface.side_effect = error
    with pytest.raises(GRPCError) as caught:
        run(find_surface(service, focus, max_attempts=3, store=True))
    assert caught.value is error
    assert service.find_surface.call_count == 2
    assert service.store_focus.call_count == 1


def test_df_rejects_wrong_interface_before_storing():
    service = NS(
        find_surface=AsyncMock(return_value=NS(zposition=0.00085)),
        store_focus=AsyncMock(),
    )
    focus = NS(get_position=AsyncMock(return_value=NS(value=0.00085)))
    with pytest.raises(ValueError):
        run(
            find_surface(service, focus, store=True, bounds=AxisRange(0.00095, 0.00105))
        )
    service.store_focus.assert_not_called()


def test_swaf_uses_meters_and_explicit_legacy_override():
    from zen_api_utils.autofocus import run_software_autofocus

    service = NS(find_auto_focus=AsyncMock(return_value=NS(focus_position=0.001)))
    result = run(
        run_software_autofocus(service, "swaf", timeout_s=12, rpc_timeout_s=18)
    )
    assert result.z_m == 0.001
    request = service.find_auto_focus.call_args.args[0]
    assert request.timeout == 12
    assert service.find_auto_focus.call_args.kwargs == {"timeout": 18}
    service.find_auto_focus.return_value = NS(focus_position=1000.0)
    assert (
        run(
            run_software_autofocus(
                service, "swaf", result_unit="um", unit_provenance="legacy gateway"
            )
        ).z_m
        == 0.001
    )
    with pytest.raises(ValueError):
        run(run_software_autofocus(service, "swaf", result_unit="um"))


def test_tracker_identity_and_failure_count_reset_contract():
    search = AsyncMock(side_effect=FocusSearchFailed("FindSurface", 1))
    state = AsyncMock(return_value=("plate", 0, 0, 2))
    tracker = DefiniteFocusTracker(
        search,
        start_for=lambda last: last,
        result_bounds=AxisRange(0, 1),
        state_provider=state,
        max_consecutive_failures=2,
    )
    assert run(tracker.find_surface()) is None
    tracker.reset()
    assert tracker.consecutive_failures == 1
    with pytest.raises(DefiniteFocusFault):
        run(tracker.find_surface())
    search.side_effect = None
    search.return_value = FocusResult(0.1, 1)
    assert run(tracker.find_surface()).z_m == 0.1
    state.return_value = ("other plate", 0, 0, 2)
    with pytest.raises(CarrierChanged):
        run(tracker.find_surface())


def test_verified_optics_validates_both_targets_before_either_move():
    from zen_api_utils.changers import set_optics_verified

    objective = NS(
        get_objectives=AsyncMock(return_value=NS(objectives=[NS(position=2)])),
        move_to=AsyncMock(),
        get_position=AsyncMock(return_value=NS(value=2)),
    )
    optovar = NS(
        get_optovars=AsyncMock(return_value=NS(optovars=[NS(position=1)])),
        move_to=AsyncMock(),
        get_position=AsyncMock(return_value=NS(value=1)),
    )
    with pytest.raises(ValueError):
        run(set_optics_verified(objective, optovar, 2, 3))
    objective.move_to.assert_not_called()
    optovar.move_to.assert_not_called()
    assert run(set_optics_verified(objective, optovar, 2, 1)) == (2, 1)


def test_run_owner_is_recorded_before_acquisition_can_fail(tmp_path):
    service, _ = acquisition_service(tmp_path)
    owned = []
    error = GRPCError(Status.UNAVAILABLE)
    service.run_experiment.side_effect = error
    with pytest.raises(GRPCError) as caught:
        run(
            experiment.run_experiment_from_path(
                service, "one.czexp", on_loaded=owned.append
            )
        )
    assert caught.value is error
    assert owned == ["owned-id"]
