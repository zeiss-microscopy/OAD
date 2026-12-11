"""Verify clone-only experiment editing without connecting to ZEN."""

import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from python_examples.acquisition import assign_stage_positions_to_wells as example


@pytest.fixture
def services(monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    calls = []

    def operation(name, result=None):
        async def run(request):
            calls.append((name, request))
            return result

        return AsyncMock(side_effect=run)

    experiments = SimpleNamespace(
        load=operation("load", SimpleNamespace(experiment_id="original")),
        clone=operation("clone", SimpleNamespace(experiment_id="clone")),
        save=operation("save"),
    )
    tiles = SimpleNamespace(
        is_tiles_experiment=operation(
            "check", SimpleNamespace(is_tiles_experiment=True)
        ),
        clear=operation("clear"),
        add_positions=operation("add"),
    )
    channel = Mock()
    connect = Mock(return_value=(channel, {}))
    geometry = SimpleNamespace(
        rows=8,
        columns=12,
        assign_positions=Mock(
            return_value=[
                SimpleNamespace(well_id="A1", well_row=0, well_column=0),
            ]
        ),
    )
    positions = [
        SimpleNamespace(
            x=4500.0,
            y=8500.0,
            z=-8000.0,
            block_index=0,
            scene_index=0,
            position_name="P1",
        )
    ]
    monkeypatch.setattr(example, "load_carrier_geometry", Mock(return_value=geometry))
    monkeypatch.setattr(
        example, "load_experiment_positions", Mock(return_value=positions)
    )

    @asynccontextmanager
    async def connection(config):
        active_channel, metadata = connect(config)
        try:
            yield active_channel, metadata
        finally:
            active_channel.close()

    monkeypatch.setattr(example, "open_zen_channel", connection)
    monkeypatch.setattr(
        example, "ExperimentServiceStub", Mock(return_value=experiments)
    )
    monkeypatch.setattr(example, "TilesServiceStub", Mock(return_value=tiles))
    monkeypatch.setattr(example, "SELECTED_WELL", None)
    monkeypatch.setattr(example, "OVERWRITE_EXPERIMENT", False)
    return SimpleNamespace(
        experiments=experiments,
        tiles=tiles,
        channel=channel,
        connect=connect,
        calls=calls,
        geometry=geometry,
        positions=positions,
    )


def test_clones_adds_meter_positions_and_saves_without_overwriting(
    services, capsys
) -> None:
    asyncio.run(example.main())
    example.load_carrier_geometry.assert_called_once_with(example.EMPTY_EXPERIMENT)
    example.load_experiment_positions.assert_called_once_with(
        example.EXPERIMENT_WITH_POSITIONS
    )
    assert [name for name, _ in services.calls] == [
        "load",
        "check",
        "clone",
        "clear",
        "add",
        "save",
    ]
    requests = dict(services.calls)
    assert requests["load"].experiment_name == example.EMPTY_EXPERIMENT.stem
    assert requests["clone"].experiment_id == "original"
    assert all(
        requests[name].experiment_id == "clone" for name in ("clear", "add", "save")
    )
    (position,) = requests["add"].positions
    assert (position.x, position.y, position.z) == pytest.approx(
        (0.0045, 0.0085, -0.008)
    )
    assert (
        requests["save"].experiment_name
        == f"{example.EMPTY_EXPERIMENT.stem}_with_positions"
    )
    assert requests["save"].allow_override is False
    services.channel.close.assert_called_once()
    assert "Saved ZEN experiment:" in capsys.readouterr().out


@pytest.mark.parametrize("invalid", ["missing-z", "nonfinite", "unassigned", "empty"])
def test_invalid_positions_fail_before_connecting(services, invalid) -> None:
    if invalid == "missing-z":
        services.positions[0].z = None
    elif invalid == "nonfinite":
        services.positions[0].z = float("nan")
    elif invalid == "unassigned":
        services.geometry.assign_positions.return_value = [None]
    else:
        services.positions.clear()
    with pytest.raises(ValueError):
        asyncio.run(example.main())
    services.connect.assert_not_called()


def test_inactive_tiles_dimension_prevents_cloning_and_closes_channel(services) -> None:
    services.tiles.is_tiles_experiment.side_effect = None
    services.tiles.is_tiles_experiment.return_value = SimpleNamespace(
        is_tiles_experiment=False
    )
    with pytest.raises(ValueError, match="not activated"):
        asyncio.run(example.main())
    services.experiments.clone.assert_not_awaited()
    services.channel.close.assert_called_once()


def test_add_failure_prevents_save_and_closes_channel(services) -> None:
    services.tiles.add_positions.side_effect = RuntimeError("add failed")
    with pytest.raises(RuntimeError, match="add failed"):
        asyncio.run(example.main())
    services.experiments.save.assert_not_awaited()
    services.channel.close.assert_called_once()


def test_save_failure_is_not_reported_as_success(services, capsys) -> None:
    services.experiments.save.side_effect = RuntimeError("name already exists")
    with pytest.raises(RuntimeError, match="name already exists"):
        asyncio.run(example.main())
    services.channel.close.assert_called_once()
    assert "Saved ZEN experiment:" not in capsys.readouterr().out


def test_overwrite_option_applies_only_to_new_experiment_name(
    services, monkeypatch
) -> None:
    monkeypatch.setattr(example, "OVERWRITE_EXPERIMENT", True)
    asyncio.run(example.main())
    request = services.experiments.save.await_args.args[0]
    assert request.allow_override is True
    assert request.experiment_id == "clone"
    assert request.experiment_name == f"{example.EMPTY_EXPERIMENT.stem}_with_positions"
    assert request.experiment_name != example.EMPTY_EXPERIMENT.stem


def test_selected_well_filters_positions_and_preserves_matching_order(
    services, monkeypatch, capsys
) -> None:
    monkeypatch.setattr(example, "SELECTED_WELL", " a01 ")
    services.positions.extend(
        [
            SimpleNamespace(
                x=13500.0,
                y=8500.0,
                z=-7000.0,
                block_index=0,
                scene_index=1,
                position_name="P2",
            ),
            SimpleNamespace(
                x=4600.0,
                y=8500.0,
                z=-6000.0,
                block_index=0,
                scene_index=2,
                position_name="P3",
            ),
            SimpleNamespace(
                x=9000.0,
                y=8500.0,
                z=-5000.0,
                block_index=0,
                scene_index=3,
                position_name="P4",
            ),
        ]
    )
    services.geometry.assign_positions.return_value = [
        SimpleNamespace(well_id="A1", well_row=0, well_column=0),
        SimpleNamespace(well_id="A2", well_row=0, well_column=1),
        SimpleNamespace(well_id="A1", well_row=0, well_column=0),
        None,
    ]
    asyncio.run(example.main())
    added = services.tiles.add_positions.await_args.args[0].positions
    assert len(added) == 2
    assert [p.x for p in added] == pytest.approx([0.0045, 0.0046])
    assert [p.z for p in added] == pytest.approx([-0.008, -0.006])
    assert "Selected well: A1; adding 2 of 4 positions" in capsys.readouterr().out
    services.experiments.save.assert_awaited_once()


def test_selected_well_without_matches_fails_before_connecting(
    services, monkeypatch
) -> None:
    monkeypatch.setattr(example, "SELECTED_WELL", "B2")
    with pytest.raises(ValueError, match="No positions fall in selected well B2"):
        asyncio.run(example.main())
    services.connect.assert_not_called()
    services.experiments.clone.assert_not_awaited()


@pytest.mark.parametrize("well", ["", "invalid", "A0", "I1", "A13"])
def test_invalid_selected_well_fails_before_connecting(
    services, monkeypatch, well
) -> None:
    monkeypatch.setattr(example, "SELECTED_WELL", well)
    with pytest.raises(ValueError, match="invalid for this carrier"):
        asyncio.run(example.main())
    services.connect.assert_not_called()
