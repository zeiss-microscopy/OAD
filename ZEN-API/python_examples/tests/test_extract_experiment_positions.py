"""Regression tests for the offline position-export example."""

import csv
import sys
from pathlib import Path

import pytest

from python_examples.experiment_files import extract_experiment_positions as tool


@pytest.fixture
def experiment(tmp_path: Path) -> Path:
    source = tmp_path / "positions.czexp"
    source.write_text(
        """<Experiment><ExperimentBlocks><AcquisitionBlock IsActivated="true">
          <SubDimensionSetups><RegionsSetup IsActivated="true"><SampleHolder>
            <TileRegions><TileRegion Name="B3" Id="region-1">
              <CenterPosition>4500.123456,8500</CenterPosition><Z>-8000</Z>
              <Contour Type="Rectangle"/><ContourSize>548.8,396.48</ContourSize>
            </TileRegion></TileRegions>
          </SampleHolder></RegionsSetup></SubDimensionSetups>
        </AcquisitionBlock></ExperimentBlocks></Experiment>""",
        encoding="utf-8",
    )
    return source


def test_cli_keeps_zero_based_csv_and_displays_one_based_indices(
    experiment: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
) -> None:
    destination = tmp_path / "output" / "positions.csv"
    monkeypatch.setattr(
        sys, "argv", ["extract", str(experiment), "--output", str(destination)]
    )
    monkeypatch.setenv("COLUMNS", "300")

    tool.main()

    with destination.open(encoding="utf-8", newline="") as stream:
        (row,) = csv.DictReader(stream)
    assert (row["well_row"], row["well_column"], row["field_index"]) == ("1", "2", "0")
    assert row["stage_x_um"] == "4500.123456"
    assert (row["tile_width_um"], row["tile_height_um"]) == ("548.8", "396.48")
    output = capsys.readouterr()
    display_row = next(
        line for line in output.out.splitlines() if "|" in line and "B3" in line
    )
    assert [value.strip() for value in display_row.split("|")[1:-1]][:7] == [
        "1",
        "1",
        "B3",
        "1",
        "2",
        "3",
        "1",
    ]
    assert "Extracted 1 positions in 1 wells" in output.err


def test_dataframe_uses_utility_indices_without_double_conversion(
    experiment: Path,
) -> None:
    pytest.importorskip("pandas")
    table = tool.extract_positions_dataframe(experiment)
    assert table.loc[0, ["well_row", "well_column", "field_index"]].tolist() == [
        1,
        2,
        0,
    ]
    assert table.loc[0, "tile_width_um"] == 548.8
    assert str(table["field_index"].dtype) == "Int64"


def test_cli_refuses_to_overwrite_experiment(
    experiment: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    original = experiment.read_bytes()
    monkeypatch.setattr(
        sys, "argv", ["extract", str(experiment), "--output", str(experiment)]
    )
    with pytest.raises(SystemExit) as error:
        tool.main()
    assert error.value.code == 2
    assert experiment.read_bytes() == original
    assert "--output must not overwrite" in capsys.readouterr().err


def test_cli_reports_empty_position_list(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    source = tmp_path / "empty.czexp"
    source.write_text("<Experiment><ExperimentBlocks/></Experiment>", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["extract", str(source)])
    with pytest.raises(SystemExit) as error:
        tool.main()
    assert error.value.code == 2
    assert "No acquisition positions found" in capsys.readouterr().err
