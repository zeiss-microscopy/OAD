# Focus

Focus-drive, Definite Focus and software autofocus examples. Definite Focus requires that feature; it is not inherently CD7-only.

| Example or helper | Entry points | Brief description |
| --- | --- | --- |
| [zenapi_utils_definite_focus.py](zenapi_utils_definite_focus.py) **recommended** · [original reference](zenapi_definite_focus_find.py) · [comparison entry](zenapi_definite_focus_find_improved.py) | `main(), run_example(...)` | Validated find/store/optional displacement/recall with one maintained recipe. |
| [zenapi_definite_focus_stabilize.py](zenapi_definite_focus_stabilize.py) | `main(...)` | Demonstrate Definite Focus stabilization controls. |
| [zenapi_swaf_improved.py](zenapi_swaf_improved.py) **recommended** · [original reference](zenapi_swaf.py) | `main(...)` | Edit supported autofocus parameters on a clone and run software autofocus. |
| [zenapi_utils_focus.py](zenapi_utils_focus.py) | `main()` | Read focus, optionally move Z or run SWAF using utility helpers. |
| [zenapi_zdrive_improved.py](zenapi_zdrive_improved.py) **recommended** · [original reference](zenapi_zdrive.py) | `main(...)` | Read and move the focus drive; the improved version verifies Z and limits. |

See the [main example catalog](../README.md) for setup, shared resources and running instructions.

`zenapi_utils_definite_focus.py` owns the find/store/displace/recall recipe. The older improved entry forwards its settings to that recipe. Stabilization and generic versus CD7 focus remain distinct demonstrations.
