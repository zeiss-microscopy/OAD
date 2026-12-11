# Acquisition

Experiment configuration, positions, wells, tile regions and complete acquisition examples. Requires ZEN; acquisition can move hardware.

| Example or helper | Entry points | Brief description |
| --- | --- | --- |
| [assign_stage_positions_to_wells.py](assign_stage_positions_to_wells.py) | `main()` | Assign parsed positions to template wells and configure a clone. |
| [run_experiment_well_positions_improved.py](run_experiment_well_positions_improved.py) **recommended** · [original reference](run_experiment_well_positions.py) | `count_czi_objects(...), main()` | Acquire planned positions until each well reaches its cumulative object target. |
| [zenapi_experiment_methods.py](zenapi_experiment_methods.py) | `check_experiment_api(...)` | Tour experiment load, clone, save, execution and lifecycle APIs. |
| [zenapi_experiment_status.py](zenapi_experiment_status.py) | `main(...)` | Observe acquisition progress through experiment status updates. |
| [zenapi_guidedacq_improved.py](zenapi_guidedacq_improved.py) **recommended** · [original reference](zenapi_guidedacq.py) | `gca_run_overviewscan(...), gca_run_detailscan(...), main(...)` | Segment an overview and acquire rectangle, ellipse or polygon detail regions. |
| [zenapi_positions.py](zenapi_positions.py) | `main(...)` | Replace the position list of an experiment clone. |
| [zenapi_sample_carrier_well_activation_improved.py](zenapi_sample_carrier_well_activation_improved.py) **recommended** · [original reference](zenapi_sample_carrier_well_activation.py) | `main(...); configure_wells(...) in improved copy` | Activate/deactivate experiment containers; improved copy avoids live CD7 queries. |
| [zenapi_tileregion.py](zenapi_tileregion.py) | `main(...)` | Configure a rectangular tile region using supported RPCs. |
| [zenapi_tracks.py](zenapi_tracks.py) | `main(...)` | Inspect and modify experiment tracks/channels. |
| [zenapi_utils_acquisition.py](zenapi_utils_acquisition.py) | `main()` | Run a single-output experiment by path, with owned stop/collection handling. |
| [zenapi_zstack.py](zenapi_zstack.py) | `main(...)` | Inspect and configure a clone's Z-stack, then acquire. |

See the [main example catalog](../README.md) for setup, shared resources and running instructions.
