# CD7

CD7-only live SampleCarrier and LiveScan sample handling. Guarded motion requires a calibrated profile.

| Example or helper | Entry points | Brief description |
| --- | --- | --- |
| [zenapi_cd7_utils.py](zenapi_cd7_utils.py) | `load_profile(...), main(args)` | Read CD7 configuration or perform guarded tray operations from a calibrated profile. |
| [zenapi_sample_carrier_CD7_improved.py](zenapi_sample_carrier_CD7_improved.py) **recommended** · [original reference](zenapi_sample_carrier_CD7.py) | `main(...)` | Read the live CD7 carrier/current well and optionally travel between wells. |
| [zenapi_sample_handling_CD7_improved.py](zenapi_sample_handling_CD7_improved.py) **recommended** · [original reference](zenapi_sample_handling_CD7.py) | `main(...); apply_configuration(...) in improved copy` | Read/change LiveScan configuration and demonstrate tray loading/ejection. |
| [workflow/cd7_workflow.py](workflow/cd7_workflow.py) **comparison reference** | `main()` | Original plate acquisition with optional focus/stack changes and background analysis. |
| [workflow_improved/cd7_workflow.py](workflow_improved/cd7_workflow.py) **recommended** | `validate_settings(), main()` | Required CD7 preflight, calibrated dry travel/refocus and owned acquisition/task cleanup. |
| [well_tasks.py](workflow_improved/well_tasks.py) **recommended** · [original reference](workflow/well_tasks.py) | `move_to_well(...), run_swaf(...), update_zstack_experiment(...), run_acquisition(...)` | Per-well motion/focus/acquisition steps and well-order optimization. |
| [workflow/analysis_queue.py](workflow/analysis_queue.py) | `wait_for_file_ready(...), enqueue_when_ready(...), analysis_worker(...)` | Background file polling and threaded analysis handoff; reused by the improved workflow. |
| [workflow/image_analysis.py](workflow/image_analysis.py) | `run_analysis(...)` | Count objects per Z plane in a CZI. |
| [workflow_config.py](workflow_improved/workflow_config.py) **recommended** · [original reference](workflow/workflow_config.py) | Editable settings | Well list, experiment names, focus/optics policy and output/analysis settings. |
| [workflow/test_image_analysis.py](workflow/test_image_analysis.py) | `main()` | Local analysis demonstration using the adjacent `Z=7.czi` fixture. |
| [workflow/test_well_order.py](workflow/test_well_order.py) | `OptimizeWellOrderTests` | Offline checks of deterministic well-order optimization. |

See the [main example catalog](../README.md) for setup, shared resources and running instructions.

## Shared workflow support

Both workflows import these implementations directly. Original workflow helper paths remain compatibility exports; the improved workflow no longer depends on the original workflow's implementation modules.

| Module | Functions | Purpose |
| --- | --- | --- |
| [common/well_order.py](common/well_order.py) | `optimize_well_order` | One deterministic optimizer retaining order/tie/duplicate behavior. |
| [common/analysis_queue.py](common/analysis_queue.py) | `wait_for_file_ready`, `enqueue_when_ready`, `analysis_worker` | Shared readiness/analysis queue. |
| [common/image_analysis.py](common/image_analysis.py) | `run_analysis` | Shared per-plane CZI analysis. |
