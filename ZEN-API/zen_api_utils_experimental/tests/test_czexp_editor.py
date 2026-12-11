"""Experimental XML editing tested offline, including rollback and block scope."""

import inspect
import warnings
import xml.etree.ElementTree as ET

import pytest

from zen_api_utils_experimental.czexp_editor import CzexpEditor, ExperimentalXmlWarning


BLOCK = """<AcquisitionBlock IsActivated="true"><RunMode>A,OptimizeBeforePerformEnabled,B</RunMode>
<SubDimensionSetups>
<RegionsSetup IsActivated="true"><SampleHolder><SingleTileRegionArrays>
<SingleTileRegionArray Name="A1"><SingleTileRegions>
<SingleTileRegion Name="P1"><X>1000</X><Y>2000</Y><Z>3000</Z><Unknown>preserve</Unknown></SingleTileRegion>
<SingleTileRegion Name="disabled"><IsUsedForAcquisition>false</IsUsedForAcquisition><X>4</X><Y>5</Y></SingleTileRegion>
</SingleTileRegions></SingleTileRegionArray></SingleTileRegionArrays></SampleHolder>
<SubDimensionSetups><ZStackSetup IsActivated="true"><First><Distance><Value>-.00001</Value></Distance></First>
<Last><Distance><Value>.00001</Value></Distance></Last><Interval><Distance><Value>.000002</Value></Distance></Interval>
<IsCenterMode>true</IsCenterMode></ZStackSetup></SubDimensionSetups></RegionsSetup></SubDimensionSetups>
<HelperSetups><FocusZStackMode>CurrentZ</FocusZStackMode><Detector Id="MTBLSMImagingDevice">
<FrameSize>1024,1024</FrameSize><Zoom>1,1</Zoom><Sampling>1</Sampling><SamplingMode>SR</SamplingMode>
<ScaledImageRectangleSize>414.72,414.72</ScaledImageRectangleSize><ScaledMaxImageSize>414.72,414.72</ScaledMaxImageSize>
<ScaledImageRectangle>0,0,414.72,414.72</ScaledImageRectangle><Frame>0,0,1024,1024</Frame>
<IsMaxScanSpeedSet>false</IsMaxScanSpeedSet></Detector></HelperSetups>
<Experiment><FocusZStackMode>FixedZ</FocusZStackMode><SingleTileRegion><X>999</X><Y>999</Y></SingleTileRegion></Experiment>
</AcquisitionBlock>"""
XML = f"<HardwareExperiment><UnknownRoot>untouched</UnknownRoot><ExperimentBlocks>{BLOCK}{BLOCK}</ExperimentBlocks></HardwareExperiment>"


@pytest.fixture(autouse=True)
def allow_expected_experimental_warning():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ExperimentalXmlWarning)
        yield


def editor(**kwargs):
    return CzexpEditor(XML, frame_bounds=(32, 5120), **kwargs)


def test_every_public_xml_mutator_is_marked_experimental():
    names = [
        "set_position",
        "add_single_tile_region",
        "set_tile_region_center",
        "retarget_tile_region",
        "clear_single_tile_regions",
        "set_zstack_range",
        "fit_lsm_crop",
        "set_lsm_sampling_mode_user",
        "set_lsm_scan_speed_max",
        "set_run_mode_lock",
        "fit_lsm_stack_to_box",
        "save",
    ]
    for name in names:
        method = getattr(CzexpEditor, name)
        assert method.__experimental__ is True
        assert "EXPERIMENTAL" in inspect.getdoc(method)
    with pytest.warns(ExperimentalXmlWarning, match="not officially supported"):
        editor().set_position(0.001, 0.002)


def test_position_units_and_other_blocks_and_embedded_experiments_preserved():
    edit = editor()
    before = ET.fromstring(edit.xml)
    untouched = ET.tostring(before.find("ExperimentBlocks")[1])
    embedded = ET.tostring(before.find("ExperimentBlocks")[0].find("Experiment"))
    edit.set_position(0.01, 0.02, 0.001)
    root = ET.fromstring(edit.xml)
    assert ET.tostring(root.find("ExperimentBlocks")[1]) == untouched
    assert ET.tostring(root.find("ExperimentBlocks")[0].find("Experiment")) == embedded
    position = edit.plan["acquisition_blocks"][0]["positions"][0]
    assert position["stage_position"] == {"x": 10000.0, "y": 20000.0, "z": 1000.0}
    assert root.findtext("UnknownRoot") == "untouched"
    assert root.find(".//Unknown").text == "preserve"


@pytest.mark.parametrize(
    "args", [(float("nan"), 0.1, 0.001), (0.1, True, 0.001), (0.1, 0.1, float("inf"))]
)
def test_bad_coordinate_rolls_back_entire_edit(args):
    edit = editor()
    before = edit.xml
    with pytest.raises(ValueError):
        edit.set_position(*args)
    assert edit.xml == before


def test_negative_region_index_rejected():
    edit = editor()
    with pytest.raises(ValueError):
        edit.set_position(0.1, 0.1, position_index=-1)


def test_absolute_relative_mode_and_step_validation():
    edit = editor()
    assert edit.get_focus_z_stack_mode() == "CurrentZ"
    assert edit.is_zstack_center_mode()
    before = edit.xml
    for mode, step in [("FixedZ", 1e-6), ("CurrentZ", 0), ("CurrentZ", float("nan"))]:
        with pytest.raises(ValueError):
            edit.set_zstack_range(-5e-6, 5e-6, interval_m=step, expected_mode=mode)
        assert edit.xml == before
    edit.set_zstack_range(-5e-6, 5e-6, interval_m=1e-6, expected_mode="CurrentZ")
    assert edit.get_zstack_interval_m() == 1e-6


def test_crop_requires_explicit_limits_and_reports_clamp():
    edit = CzexpEditor(XML)
    with pytest.raises(ValueError, match="frame_bounds"):
        edit.fit_lsm_crop(40)
    edit = editor()
    before = edit.xml
    with pytest.raises(ValueError):
        edit.fit_lsm_crop(40, frame_size=99999)
    assert edit.xml == before
    result = edit.fit_lsm_crop(40, frame_size=99999, allow_frame_clamp=True)
    assert result["frame_clamped"]
    assert result["actual_frame"] == 5120
    assert edit.get_lsm_pixel_size_um() == pytest.approx(40 / 5120)


def test_box_fit_rolls_back_when_later_crop_fails():
    edit = editor()
    before = edit.xml
    with pytest.raises(ValueError):
        edit.fit_lsm_stack_to_box(
            (0.01, 0.02, 0.001), (0.01, 0.01, 10e-6), expected_mode="CurrentZ"
        )
    assert edit.xml == before
    result = edit.fit_lsm_stack_to_box(
        (0.01, 0.02, 0.001), (40e-6, 30e-6, 10e-6), expected_mode="CurrentZ"
    )
    assert result["first_m"] == -5e-6
    assert result["last_m"] == 5e-6


def test_add_clear_and_atomic_save_without_overwrite(tmp_path):
    edit = editor()
    assert edit.clear_single_tile_regions() == 2
    first = edit.add_single_tile_region(0.01, 0.02, 0.001)
    second = edit.add_single_tile_region(0.02, 0.03, 0.001, name="P2")
    assert first != second
    target = tmp_path / "new.czexp"
    edit.save(target)
    contents = target.read_bytes()
    assert (
        CzexpEditor.from_file(target).plan["acquisition_blocks"][0]["position_count"]
        == 2
    )
    with pytest.raises(FileExistsError):
        edit.save(target)
    assert target.read_bytes() == contents
    assert not list(tmp_path.glob("*.tmp"))


def test_scope_selects_active_block_ordinal_and_skips_disabled():
    xml = XML.replace(
        '<AcquisitionBlock IsActivated="true">',
        '<AcquisitionBlock IsActivated="false">',
        1,
    )
    edit = CzexpEditor(xml, block_index=0)
    edit.set_position(0.01, 0.02)
    blocks = ET.fromstring(edit.xml).find("ExperimentBlocks")
    assert blocks[0].findtext(".//SingleTileRegion/X") == "1000"
    assert blocks[1].findtext(".//SingleTileRegion/X") == "10000.0"


def test_tile_retarget_requires_container_link_and_preserves_parser_geometry():
    region = '<TileRegions><TileRegion Name="A1"><CenterPosition>1000,2000</CenterPosition><Z>3000</Z><TemplateShapeId>1-1</TemplateShapeId><Contour Type="Rectangle"/><ContourSize>40,30</ContourSize></TileRegion></TileRegions>'
    xml = XML.replace("<SampleHolder>", "<SampleHolder>" + region, 1)
    edit = CzexpEditor(xml)
    before = edit.xml
    with pytest.raises(ValueError):
        edit.retarget_tile_region("B2", 0.01, 0.02)
    assert edit.xml == before
    edit.retarget_tile_region("B2", 0.01, 0.02, 0.001, shape_id="2-2")
    assert edit.get_tile_region_centers()["B2"] == (0.01, 0.02)
    assert edit.get_tile_region_shape_ids()["B2"] == "2-2"


def test_focus_search_prevents_box_fit_without_mutation():
    xml = XML.replace(
        "<HelperSetups>",
        "<HelperSetups><FocusSetup><FocusStrategy><SearchAction>FindSurface</SearchAction></FocusStrategy></FocusSetup>",
        1,
    )
    edit = CzexpEditor(xml, frame_bounds=(32, 5120))
    before = edit.xml
    with pytest.raises(ValueError, match="Focus strategy"):
        edit.fit_lsm_stack_to_box(
            (0.01, 0.02, 0.001), (40e-6, 30e-6, 10e-6), expected_mode="CurrentZ"
        )
    assert edit.xml == before
