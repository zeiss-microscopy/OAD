# Image analysis

Offline CZI segmentation and geometry demonstrations. Requires the CZI/image-analysis dependencies; no microscope connection is needed.

| Example or helper | Entry points | Brief description |
| --- | --- | --- |
| [segment_image.py](segment_image.py) | `main()` | Segment an overview CZI and display image/polygon results. |
| [segment_objects.py](segment_objects.py) | `execute(...), autoThresholding(...), bbox2stageXY(...)` | Threshold, label and measure CZI objects and convert geometry to stage coordinates. |
| [segment_objects_scale.py](segment_objects_scale.py) | `main()` | Demonstrate segmented polygons and scaled geometry. |

See the [main example catalog](../README.md) for setup, shared resources and running instructions.
