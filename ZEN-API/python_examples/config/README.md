# Example configuration

Connection templates remain in this folder. `my_config.ini` is private and ignored by Git; create it locally when required. Instrument-specific paths and calibration must be supplied for the actual installation.

## Example data

Bundled example assets live in [data](data/), which is the default used by the examples. Set `ZEN_API_EXAMPLES_DATA_DIR` before importing example modules to use another fixture directory. For example, in Python:

```python
import os

os.environ["ZEN_API_EXAMPLES_DATA_DIR"] = r"D:\ZEN_example_data"
from python_examples.experiment_files import extract_experiment_positions
```

The directory should contain the inputs used by the selected example, such as `OverViewScan.czi`, `ZEN_API_Test_CD7_Random_Positions.czexp`, `ZEN_API_Test_CD7_empty_W96.czexp` or `StageMarks_Brainslide_CD7.czstm`. Absolute paths are recommended; relative overrides are resolved against `python_examples`. Individual scripts can instead be given explicit input paths.

No data is fetched automatically. Missing inputs raise an explanatory error before hardware work or output creation. Tests use small generated/local fixtures and do not depend on the bundled or external datasets. CZI placeholders in path tests are never decoded.

Analysis exports use explicit folders under `python_examples/output`; choose a new output folder for another run. Existing acquisition outputs are preserved. Use a new output name rather than deleting an earlier acquisition.

CD7 guarded operations additionally require a calibrated copy of [cd7_profile.template.json](cd7_profile.template.json); its supplied null values cannot initiate guarded motion.
