# Shared CD7 workflow support

These modules support both workflow entry points without depending on either orchestrator. No microscope operation runs on import.

| Module | Entry points | Purpose |
| --- | --- | --- |
| [well_order.py](well_order.py) | `optimize_well_order` | Deterministic well order with stable ties and retained duplicates. |
| [analysis_queue.py](analysis_queue.py) | `wait_for_file_ready`, `enqueue_when_ready`, `analysis_worker` | File polling and threaded analysis handoff. |
| [image_analysis.py](image_analysis.py) | `run_analysis` | Object counting per CZI Z plane. |

The original workflow's helper paths export these same functions for compatibility. The improved orchestrator owns bounded readiness, acquisition cleanup and queue draining. The original orchestrator remains a comparison reference.
