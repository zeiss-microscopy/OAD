# ZEN API Python examples

Examples are grouped by task. Original scripts and their `_improved.py` counterparts stay together for comparison. Prefer the improved copy where available; it adds validation, managed connections or clearer ownership. Recommended versions and retained comparison references are identified in each topic catalog.

## SmartMic acknowledgment and code provenance

Parts of the `zen_api_utils` functionality demonstrated by these examples reuse and adapt code and workflow concepts from [SmartMic](https://github.com/Mike587/SmartMic), created by **Michael Stebler** at **[ScopeM, ETH Zurich](https://scopem.ethz.ch)**. We acknowledge Michael Stebler and the ScopeM team for this work. The upstream copyright holder is **ETH Zurich (ScopeM)**, © 2026.

The adaptations include focus and autofocus handling, Definite Focus tracking, CD7 carrier/bottom checks, guarded motion and LiveScan tray procedures. The separate experimental CZEXP editor also draws on SmartMic. These contributions were adapted for the asynchronous `zen_api_utils` interfaces and the examples in this repository; they are modified derivatives and do not imply upstream endorsement or hardware qualification. The [integration inventory](../zen_api_utils/design/smartmic-function-inventory.csv) records the source-to-utility mappings.

SmartMic is distributed under the [MIT License](https://github.com/Mike587/SmartMic/blob/main/LICENSE). Its notice is reproduced below. Existing ZEISS, Sebastian Rhode and other third-party copyright and permission notices continue to apply to their respective contributions.

<details>
<summary>SmartMic copyright and MIT license notice</summary>

```text
MIT License

Copyright (c) 2026 ETH Zurich (ScopeM)

Created by: Michael Stebler

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

</details>

## Folder catalog

| Folder | Contents |
| --- | --- |
| [hardware/](hardware/README.md) | General stage, camera, optical-changer and microscope initialization examples. Requires the corresponding microscope services. |
| [focus/](focus/README.md) | Focus-drive, Definite Focus and software autofocus examples. Definite Focus requires that feature; it is not inherently CD7-only. |
| [acquisition/](acquisition/README.md) | Experiment configuration, positions, wells, tile regions and complete acquisition examples. Requires ZEN; acquisition can move hardware. |
| [streaming/](streaming/README.md) | Live pixel reception, Qt viewers, benchmarking and OME-Zarr output. GUI/model examples require their optional Qt/qasync/model dependencies. |
| [experiment_files/](experiment_files/README.md) | Offline read-only CZEXP plan/position inspection and JSON/CZMBI export. No microscope connection is needed. |
| [image_analysis/](image_analysis/README.md) | Offline CZI segmentation and geometry demonstrations. Requires the CZI/image-analysis dependencies; no microscope connection is needed. |
| [cd7/](cd7/README.md) | CD7-only live SampleCarrier and LiveScan sample handling. Guarded motion requires a calibrated profile. |
| [zencore_jobs/](zencore_jobs/README.md) | WorkflowService job examples for ZEN core. Job services and job resources are distinct from microscope acquisition control. |
| [experimental/](experimental/README.md) | Direct CZEXP XML modification is unsupported by ZEISS, experimental and used at your own risk. Requires the separate `zen_api_utils_experimental` distribution via the `[experimental]` extra. |
| [shared/](shared/README.md) | Support modules imported by multiple example groups. These are not standalone acquisition workflows. |
| [cd7/workflow/](cd7/workflow/README.md) | Comparison reference: original per-well CD7 acquisition and background analysis. |
| [cd7/workflow_improved/](cd7/workflow_improved/README.md) | Guarded CD7 dry travel/refocus, reusable acquisition clone and bounded task cleanup. |
| [config/](config/) | Shared connection configuration and `cd7_profile.template.json`. |
| [configured data](config/README.md#example-data) | Bundled CZI/CZEXP fixtures and saved stage marks; ZEN_API_EXAMPLES_DATA_DIR selects another dataset. |
| [ai_models/](ai_models/) | CZANN model assets used by image-processing examples. |
| [python_env/](python_env/) | Environment definitions with control, GUI and image-analysis dependencies. |
| [tests/](tests/) | Offline regression checks for examples, ownership and resource paths. |

## Running and configuring examples

Install a matching generated `zen_api` and `zen_api_utils` pair in the chosen Python environment. The [environment files](python_env/) describe additional dependencies for image analysis, Qt viewers and inference. Install the experimental extra only for direct XML editing. Available microscope initialization/calibration RPCs depend on the generated API version; the improved initialization example reports unavailable capabilities explicitly.

Open a script in an IDE, edit its settings and run it normally. Direct file execution resolves repository resources from `__file__`, so the current working directory does not need to be the repository or the topic folder. Importing `python_examples...` requires OAD's `ZEN-API` directory on Python's module search path, as when starting Python from that directory.

For example, from Python started in OAD's `ZEN-API` directory:

```python
import asyncio
from python_examples.hardware import zenapi_utils_readonly

asyncio.run(zenapi_utils_readonly.main())
# In an async notebook: await zenapi_utils_readonly.main()
```

Scripts with existing command-line interfaces retain them. The improved control scripts use editable settings; some older examples still define `main(args)`. Consult the topic catalog's entry-point column before calling an example.

- Connection defaults live in [config/config.ini](config/config.ini). Examples that previously used a private `my_config.ini` now expect `config/my_config.ini`; create/configure that local file when using those examples. It remains ignored by Git.
- Shared [paths.py](shared/paths.py) defines `CONFIG_DIR`, `DATA_DIR`, `MODELS_DIR` and `OUTPUT_DIR`. Repository resource defaults use these directories rather than the current working directory; explicitly supplied output paths can still be relative to it.
- CLI paths explicitly supplied by the user keep their normal meaning. ZEN server-side experiment/image paths and instrument-specific absolute settings must be adapted to the actual installation. They are not redirected into repository fixture directories.
- CD7 motion needs an instrument-calibrated copy of [cd7_profile.template.json](config/cd7_profile.template.json). The null-filled template cannot validate or initiate motion. Follow the [improved workflow calibration notes](cd7/workflow_improved/README.md).
- Examples can configure experiments, move hardware or acquire images. Generic preflight checks acquisition idle only. Hardware behavior still requires later validation; the automated checks use fake services/local files.

Experiment-level well activation belongs in `acquisition/`; it is distinct from the CD7-only live `GetInfo`, `GetCurrentContainer`, `MoveToContainer` and LiveScan operations. Read-only CZEXP parsing belongs in `experiment_files/`, separate from unsupported XML mutation in `experimental/`.

## Recommended examples and comparison references

Use the topic catalogs above to choose an example. For the 12 original/improved pairs, the improved entry is recommended and the original remains a comparison reference. Definite Focus find/store/recall has one maintained recipe in [zenapi_utils_definite_focus.py](focus/zenapi_utils_definite_focus.py); the earlier improved entry delegates to it and preserves its editable settings. No hardware example has been retired or deleted.

The small OME-Zarr entry point, stage XY/unified-axis/stage-mark examples, blocking acquisition/status/pixel-stream demonstrations, generic/CD7 focus, and read-only CZEXP/experimental XML editing remain separate. Their purposes and support requirements differ.

## Naming updates

Job scripts now use lowercase names; the image-segmentation filename spelling is corrected. Update saved IDE launch configurations and external imports to the following paths:

| Previous file | Current file |
| ------------- | ------------ |
| `image_analysis/segement_image.py` | [segment_image.py](image_analysis/segment_image.py) |
| `zencore_jobs/GetAvailailableJobTemplates.py` | [list_job_templates.py](zencore_jobs/list_job_templates.py) |
| `zencore_jobs/system_day.py` | [inspect_job_templates.py](zencore_jobs/inspect_job_templates.py) |
| `zencore_jobs/RunJob.py` | [run_job.py](zencore_jobs/run_job.py) |
| `zencore_jobs/StartJob.py` | [start_job.py](zencore_jobs/start_job.py) |
| `zencore_jobs/StopJob.py` | [stop_job.py](zencore_jobs/stop_job.py) |
| `zencore_jobs/UnloadJob.py` | [unload_job.py](zencore_jobs/unload_job.py) |

## Offline checks

From OAD's `ZEN-API` directory, install the example test dependencies with
`python -m pip install -r python_examples/requirements-test.txt`, then run
`python -m pytest python_examples/tests python_examples/cd7/workflow/test_well_order.py`.
Install the matching API and utility packages first. The CI example environment
uses Python 3.12 for native CZI-reader wheels; this does not narrow the core
utility package's Python 3.12-3.15 support.

Pure decoder/metric checks in `tests/test_pixel_stream_safety.py` run without Qt; viewer-specific checks in `tests/test_review_fixes.py` require Qt/qasync.

The CD7 optimizer tests are in `cd7/workflow/test_well_order.py`

`test_image_analysis.py` is a local CZI demonstration, not a microscope test.

## Behavior and compatibility

Bundled assets default to `config/data`. Set `ZEN_API_EXAMPLES_DATA_DIR` before importing examples to use another folder. Relative overrides resolve against `python_examples`, not the working directory. Missing inputs fail before hardware work with configuration guidance; assets are never downloaded automatically. See [data configuration](config/README.md).

The original [microscope initialization tour](hardware/zenapi_mic_initialization.py) is a **historical reference**: its calibration messages are absent from current checked-in API clients. Use [the capability-aware improved example](hardware/zenapi_mic_initialization_improved.py).

The viewers use the Qt binding selected by PyQtGraph for qasync too; supplied environments use PyQt5. Model packages are imported only for model processing. Stream startup sends the receiver request before acquisition starts. This is client readiness: the API provides no separate subscription acknowledgement, and gateway support/first-frame behavior require later hardware validation.

Short control scripts close channels on errors as well as success, check utility save results, and preserve existing CZI outputs. Server-side experiment replacement and Delete demonstrations require explicit opt-in settings. Offline analysis creates a new output folder and does not process or write on import. Original tutorials remain comparison references while shared helpers have one maintained implementation.

The basic polling viewer requires the `GetNextFrame` messages added in generated API **2026.11.1**. On older clients it reports a capability error before opening a channel. The monitor-based viewer remains usable with the checked-in 2026.5.1 and 2026.7.1 APIs.
