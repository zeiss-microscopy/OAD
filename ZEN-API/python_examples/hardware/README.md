# Hardware

General stage, camera, optical-changer and microscope initialization examples. Requires the corresponding microscope services.

| Example or helper | Entry points | Brief description |
| --- | --- | --- |
| [zenapi_camera_LM.py](zenapi_camera_LM.py) | `main(...)` | Read camera settings and demonstrate camera APIs. |
| [zenapi_changers.py](zenapi_changers.py) | `main(...)` | Operate objective, optovar, reflector and filter changers. |
| [zenapi_mic_initialization_improved.py](zenapi_mic_initialization_improved.py) **recommended** · [original reference](zenapi_mic_initialization.py) | `main(...)` | Historical API tour; prefer the improved capability-aware initialization example. |
| [zenapi_objectivechanger_improved.py](zenapi_objectivechanger_improved.py) **recommended** · [original reference](zenapi_objectivechanger.py) | `main(...)` | List and switch objectives and optovars. |
| [zenapi_stage_LM_improved.py](zenapi_stage_LM_improved.py) **recommended** · [original reference](zenapi_stage_LM.py) | `main(...)` | Read XY, move to example targets, and return to the initial position. |
| [zenapi_stage_LM_stagemarks.py](zenapi_stage_LM_stagemarks.py) | `main(...)` | Load saved stage marks and move to selected coordinates. |
| [zenapi_stage_unified.py](zenapi_stage_unified.py) | `main(...)` | Demonstrate unified stage-axis position and motion APIs. |
| [zenapi_utils_readonly.py](zenapi_utils_readonly.py) | `main()` | Read stage, focus and active optics without requesting movement. |
| [zenapi_utils_stage_motion.py](zenapi_utils_stage_motion.py) | `main()` | Configure optional stage speed/acceleration and report partial results. |

See the [main example catalog](../README.md) for setup, shared resources and running instructions.
