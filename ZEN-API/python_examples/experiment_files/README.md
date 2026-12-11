# Experiment files

Offline read-only CZEXP plan/position inspection and JSON/CZMBI export. No microscope connection is needed.

| Example or helper | Entry points | Brief description |
| --- | --- | --- |
| [extract_experiment_positions.py](extract_experiment_positions.py) | `extract_positions(...), print_positions(...), main()` | Read CZEXP positions/wells and display or export them as a table/CSV. |
| [use_czexp_extractor_improved.py](use_czexp_extractor_improved.py) **recommended** · [original reference](use_czexp_extractor.py) | `main(); export_plan(...) in improved copy` | Extract an acquisition plan and export reduced JSON plus compatible CZMBI. |

See the [main example catalog](../README.md) for setup, shared resources and running instructions.
