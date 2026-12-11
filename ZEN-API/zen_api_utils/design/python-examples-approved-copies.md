# Approved Python example copies

Implemented on 27 November 2026: **H01–H08, A11–A13, A16 and C01**. This is an internal implementation record for the [example review](python-examples-utils-review.md). Hardware verification remains pending.

## File organization

Keep the existing scripts and use distinct improved copies. Standalone examples have an `_improved.py` suffix within their topic folder; the coupled C01 workflow has its own `cd7_workflow_improved` directory. This keeps comparisons and existing relative asset paths straightforward. An `archive` directory would be appropriate only after deliberately retiring originals, following hardware testing. Git history provides the revision record; these example copies are comparison versions, not an independent backup system.

At the original copy-creation stage, all **108 pre-existing files** under `python_examples` were compared with their pre-implementation SHA-256 hashes and were byte-for-byte unchanged at that stage. This included all original scripts, tests and data. The later folder reorganization updates locations, imports and local resource paths across the examples; acquisition behavior is retained. See the [current catalog](../../python_examples/README.md).

## Implemented mapping

| Approval | New copy | Main change / behavior |
| --- | --- | --- |
| H01 | [zenapi_zdrive_improved.py](../../python_examples/focus/zenapi_zdrive_improved.py) | Verified focus movement, calibrated limits, async pauses and return to the captured initial Z only after success. |
| H02 | [zenapi_stage_LM_improved.py](../../python_examples/hardware/zenapi_stage_LM_improved.py) | Validate the complete XY route, verify movement/readback, preserve the original two-point demonstration and optional return. No implicit CD7 retraction or speed changes. |
| H03 | [zenapi_objectivechanger_improved.py](../../python_examples/hardware/zenapi_objectivechanger_improved.py) | Display inventories, validate all slots before movement and verify each objective/optovar pair with configured settling. |
| H04 | [zenapi_definite_focus_find_improved.py](../../python_examples/focus/zenapi_definite_focus_find_improved.py) | Explicit start/window, bounded find/store/recall, optional validated displacement. No fixed blind approach. |
| H05 | [zenapi_swaf_improved.py](../../python_examples/focus/zenapi_swaf_improved.py) | Preserve supported parameter edits on a clone; check save success; bounded SWAF on that same ID; fresh post-failure Z readback. |
| H06 | [zenapi_sample_carrier_CD7_improved.py](../../python_examples/cd7/zenapi_sample_carrier_CD7_improved.py) | **CD7-only live carrier reads.** Unknown current well is valid. Optional guarded well travel requires calibration and refuses immersion. Default is read-only. |
| H07 | [zenapi_sample_handling_CD7_improved.py](../../python_examples/cd7/zenapi_sample_handling_CD7_improved.py) | **CD7-only LiveScan.** Immutable configuration snapshot, explicit supported SetConfiguration RPC, guarded load/eject with notifications and postconditions. Default is read-only. |
| H08 | [use_czexp_extractor_improved.py](../../python_examples/experiment_files/use_czexp_extractor_improved.py) | Packaged read-only parser, import-safe Python functions, empty-plan checks, exclusive JSON export and optional CZMBI projection. Entirely offline. |
| A11 | [zenapi_sample_carrier_well_activation_improved.py](../../python_examples/acquisition/zenapi_sample_carrier_well_activation_improved.py) | Experiment-level container activation without live CD7 GetInfo. Read optional layout from exported metadata, validate configured names, retain the edited clone and use named acquisition with owned stop cleanup. |
| A12 | [zenapi_guidedacq_improved.py](../../python_examples/acquisition/zenapi_guidedacq_improved.py) | Keep segmentation, three region types and optional TCP display; managed channel, general preflight, validated geometry, clone ownership and actual returned CZI paths. |
| A13 | [run_experiment_well_positions_improved.py](../../python_examples/acquisition/run_experiment_well_positions_improved.py) | Validate/convert all parsed XYZ before connection; reuse one edited clone; retain cumulative per-well cutoff and collect only actual owned outputs. |
| A16 | [zenapi_mic_initialization_improved.py](../../python_examples/hardware/zenapi_mic_initialization_improved.py) | Managed connection, optional explicit initialization and generated-API capability handling. Preserve FAILED_PRECONDITION handling for optional calibration RPCs when available. |
| C01 | [cd7_workflow_improved/cd7_workflow.py](../../python_examples/cd7/workflow_improved/cd7_workflow.py) | **CD7-only orchestration:** required preflight, calibrated dry travel/refocus, clone ownership and bounded background-task shutdown. |
| C01 | [cd7_workflow_improved/well_tasks.py](../../python_examples/cd7/workflow_improved/well_tasks.py) | Guarded carrier motion, verified optics, seeded DF, bounded SWAF plus independent drive readback, supported stack edits and actual returned acquisition paths. |
| C01 | [cd7_workflow_improved/workflow_config.py](../../python_examples/cd7/workflow_improved/workflow_config.py) | Explicit instrument profile, expected carrier/optovar, objective-specific seeds and imaging offsets; no guessed slot map or focus calibration. |

All runnable copies use editable Python settings and no mandatory command-line arguments. Each can be imported without connecting to hardware. The C01 configuration and helper modules remain ordinary Python modules.

## Intentional operating choices

- **No archive or deletion:** originals are retained for comparison and later hardware testing. Unapproved rows remain proposals.
- **No XML mutation:** supported RPC changes and read-only XML extraction/export do not require the `[experimental]` extra. These copies do not modify source CZEXP XML. Unsupported direct XML editing remains in the separate experimental distribution with its existing warnings.
- **CD7 classification is per operation:** H06/H07 and C01 use live CD7 hardware. A11 uses experiment-level SampleCarrierService methods and exported metadata, without querying the live carrier. General acquisition preflight does not need CD7 or a loaded experiment.
- **Calibrated motion only:** focus/stage/optics examples require the relevant limits, seeds or settling policy before motion. Axis bounds are not collision models. Optional CD7 motion requires a real profile; the null-filled template cannot initiate travel.
- **Explicit persistent configuration:** H07 starts with an empty changes dictionary. The original illustrative refractive index and disabled measurement flags are not applied automatically. SetConfiguration remains an explicit supported RPC in the example; no new library wrapper was added.
- **Acquisition ownership:** edited clones are run by ID, never reloaded by path. Saves are checked. Names have random suffixes where acquisitions/saves need distinct outputs; no existing output is deleted to make room. Execution errors/cancellation request a bounded stop only for the owned ID and preserve the initial error.
- **Filesystem assumptions:** A12/A13 and C01 expect local access to the server-reported output folder, such as a shared/mapped drive. They do not implement remote file transfer. Collection checks destinations and handles only the returned run outputs. Exclusive output files prevent intentional replacement; simultaneous independent filesystem writers are outside the examples' coordination.
- **C01 policy:** explicitly choose/confirm calibrated dry travel before running. Move to the dry objective before guarded carrier travel, then refocus with the relevant seed after each well/optics change. Preserve the optovar. A SWAF result is not transferred to different optics: find the acquisition objective's surface again and apply its imaging offset. `MODIFY_ZSTACK=True` works without SWAF using that per-well focus. Failures abort rather than guessing a fallback or continuing with uncertain state. See the [workflow notes](../../python_examples/cd7/workflow_improved/README.md).
- **C01 analysis:** retain the original analysis worker/algorithms and copied, unchanged well-order algorithm. File readiness is bounded and background tasks are awaited/cancelled on every exit. Actual returned filenames are mapped back to their requested well for CSV output. Local file moves can briefly block, especially across volumes; direct use of ZEN's output folder avoids those moves. Cancellation cannot interrupt image analysis already executing in a worker thread.
- **A16 capability limitation:** generated **2026.11.1** exposes microscope GetState/StartInitialization; **2026.5.1 and 2026.7.1** do not. None of these three clients exposes the original example's microscope GetFocusState/GetStageState messages. The copy imports on all three versions, reports missing initialization capability before connection, and reports unavailable calibration checks without calling them or implying calibration success. No undocumented messages or alternate calibration semantics are invented. Initialization is disabled by default and requires an explicit timeout when enabled.

## Offline validation

[test_improved_examples.py](../../python_examples/tests/test_improved_examples.py) exercises the copies using fake services, temporary files and real generated request types. Coverage includes import safety, complete-route validation, verified-helper options, no return after failed motion, save failure, clone identity, cancellation/stop ownership, unknown carrier position, immutable/validated configuration, read-only parsing, nonadjacent per-well cutoff, actual returned filenames, CD7 dry-travel/refocus sequencing, stack updates without SWAF, worker failure and task cancellation.

Validation uses Python 3.13 and an isolated environment. No ZEN gateway or real hardware was contacted. The restricted sandbox stalled asyncio worker-thread wakeups, so thread-using fake-service tests ran outside it.

Recorded checks:

- **65 new-copy tests pass for each** generated API: 2026.5.1, 2026.7.1 and 2026.11.1.
- **100 tests pass** in the focused 2026.11.1 regression run: the 65 new checks plus 35 original position-example, optimizer and utility-example checks.
- Ruff import/error checks and formatting pass for all 15 copied Python files and their new test file.
- Original example/data/test content hashes are unchanged.
- A broader example test collection encountered an unrelated missing `qasync` dependency in `test_pixel_stream_safety.py`; that GUI streaming test was not part of the successful focused regression run.

Hardware follow-up must verify protocol units and actual server behavior, stage/focus direction and clearance, calibrated objective settling, DF seeds/windows and imaging offsets, dry/immersion transitions, carrier/LiveScan bottom readiness, stack endpoints, acquisition completion/stop behavior, output file visibility and real CZI analysis. Offline passes do not establish these physical postconditions.
