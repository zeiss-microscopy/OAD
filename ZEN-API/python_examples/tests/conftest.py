"""Make the example package importable when pytest is launched from any cwd."""

import atexit
import os
import sys
import tempfile
from pathlib import Path

REPOSITORY_DIR = Path(__file__).resolve().parents[2]
if str(REPOSITORY_DIR) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_DIR))

# Hermetic assets for fake-service/path tests. Never depend on a microscope's
# dataset or modify the bundled tutorial data.
_test_data = tempfile.TemporaryDirectory(prefix="zen-example-test-data-")
atexit.register(_test_data.cleanup)
_test_data_path = Path(_test_data.name)
_xml = (Path(__file__).parent / "fixtures" / "positions.czexp").read_text()
for name in (
    "ZEN_API_Test_CD7_Random_Positions.czexp",
    "ZEN_API_Test_CD7_empty_W96.czexp",
):
    (_test_data_path / name).write_text(_xml)
# Existence checks only; CZI decoding is mocked in these tests.
(_test_data_path / "OverViewScan.czi").write_bytes(b"test placeholder, not a real CZI")
(_test_data_path / "StageMarks_Brainslide_CD7.czstm").write_text("<StageMarks/>")
os.environ["ZEN_API_EXAMPLES_DATA_DIR"] = str(_test_data_path)
