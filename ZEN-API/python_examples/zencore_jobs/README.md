# ZEN core jobs

WorkflowService job examples for ZEN core. Job services and job resources are distinct from microscope acquisition control.

| Example or helper | Entry points | Brief description |
| --- | --- | --- |
| [list_job_templates.py](list_job_templates.py) | `main()` | List available job templates, including ZEN API templates. |
| [run_job.py](run_job.py) | `main()` | Run a ZEN core job using the workflow helper. |
| [start_job.py](start_job.py) | `start_job(...), main()` | Start a job and observe its status. |
| [stop_job.py](stop_job.py) | `run_job(...), main()` | Demonstrate stopping an explicitly started job. |
| [unload_job.py](unload_job.py) | `main()` | Load/check/unload a job template. |
| [inspect_job_templates.py](inspect_job_templates.py) | `main()` | Inspect job templates and workflow metadata. |
| [zenapi_workflow_tools.py](zenapi_workflow_tools.py) | `run_job(...), get_job_templates(...), monitor_status(...)` | Shared ZEN core job template, resource, execution and status helpers. |

See the [main example catalog](../README.md) for setup, shared resources and running instructions.

New job examples import `zen_api_utils.workflow` directly; `zenapi_workflow_tools.py` retains compatibility exports. Unknown resources and unsupported parameter types are rejected before any resource updates. Template loading/resource discovery still occur first. Start/Stop/Unload remain distinct examples.
