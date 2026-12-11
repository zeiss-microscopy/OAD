# Shared helpers

Support modules imported by multiple example groups. These are not standalone acquisition workflows.

| Example or helper | Entry points | Brief description |
| --- | --- | --- |
| [onnx_inference.py](onnx_inference.py) | `OnnxInferencer, ManagedOnnxSession` | Shared ONNX inference and session-lifetime helpers. |
| [paths.py](paths.py) | `EXAMPLES_DIR, CONFIG_DIR, DATA_DIR, MODELS_DIR, OUTPUT_DIR` | Resolve shared repository resources independently of the working directory. |
| [processing_tools.py](processing_tools.py) | `ArrayProcessor, segment_czi(...), create_xypoints(...)` | Shared segmentation, measurement and image-to-stage geometry helpers. |
| [control.py](control.py) | `save_experiment_checked`, `require_new_output`, `run_with_status` | Checked saves, output preservation and job observer cleanup. |
| [stream_startup.py](stream_startup.py) | `receive_frames`, `receive_then_start` | Receiver startup ordering and task ownership. |
| [image_geometry.py](image_geometry.py) | `bbox2stageXY`, `xy2stageXY`, `dimension_size` | Shared scalar/vector image-to-stage geometry in micrometers. |
| [image_processing.py](image_processing.py) | `autoThresholding`, `subtract_background` | Shared threshold/background mechanics; preserve legacy comparisons and method-specific validation. |

See the [main example catalog](../README.md) for setup, shared resources and running instructions.
