# SmartMic integration implementation status

The five implementation stages are implemented with offline tests. Hardware validation is pending because no microscope was available. This is an internal implementation record, not a hardware qualification or user guide.

The original concept is [here](smartmic-integration-concept.md); the [source inventory](smartmic-function-inventory.csv) records the SmartMic function mappings. Implementation keeps existing utility function defaults, return types, logging ownership, supported API bounds and acquisition-plan conventions.

The subsequent [approved example-copy implementation](python-examples-approved-copies.md) covers H01–H08, A11–A13, A16 and C01: 12 standalone `_improved.py` copies and three coupled modules in `python_examples/cd7/workflow_improved`. Existing examples were left unchanged at the copy-creation stage. The record distinguishes offline validation from pending hardware checks and documents generated-API limitations for microscope initialization/calibration.

The later approved [example grouping](../../python_examples/README.md) organizes all examples by task, keeps original/improved pairs together, and centralizes configuration and repository resource paths. Imports and paths in original examples/tests were updated for that move; control algorithms were retained. All original files are accounted for, and 48 configuration/data/model/environment assets retain their content hashes. The focused suite passes **118 tests for each** generated API version (2026.5.1, 2026.7.1 and 2026.11.1), including direct execution/import checks from an unrelated working directory. GUI streaming tests still require the optional Qt/qasync environment; no hardware was used.

## Implemented stages

| Stage | Implementation | Offline checks |
| --- | --- | --- |
| 1. Shared foundation | `validation`, opt-in `misc.RpcTimeoutPolicy`, closing channel context, inventory-required lookups and current `SimpleStageService` settings | Finite values and index bounds, caller deadlines, stream cardinality, channel cleanup, independent speed/acceleration, existing API regressions |
| 2. Acquisition and focus | Explicit path/named acquisition, owned output collection, typed status/results, explicit-ID stop, verified Z/XY/optics, SWAF, DF store/search/recall/tracking | No unrelated deletion or overwrite; real generated request types; remote Windows paths; split-output refusal; cancellation/error ownership; unit normalization; stable readback and bounded waits |
| 3. CD7 | Explicit instrument profile/session, `cd7.sample_carrier`, raw LiveScan, guarded tray/retraction procedures, seeded CD7 focus tracker, fresh local diagnostics | Busy/immersion refusal before motion, dry-target validation, state invalidation, serialized local operations, post-load bottom stability, retained notifications and partial-work phase information |
| 4. Experimental XML | Separate optional `zen_api_utils_experimental` distribution, transactional `CzexpEditor`, explicit active-block scope, position/region/stack/LSM edits, atomic save | Unsupported/use-at-your-own-risk warnings and metadata on all public mutators; rollback; embedded experiment and other-block preservation; no overwrite; stack-mode/geometry validation |
| 5. Packaging and examples | Base `[experimental]` extra, optional-package metadata, CI matrix coverage, five editable Python script examples and two CLI examples | Base wheel excludes direct CZEXP editor; optional wheel contains it; wheel/source metadata checks; script imports and remaining CLI `--help` runs without connections |

## Clarifications incorporated during implementation

- `SampleCarrierService` requires method-level classification. The supplied `zenapi_sample_carrier_CD7.py` explicitly marks the live `GetInfo`, `GetCurrentContainer` and `MoveToContainer` use case CD7-only. Those new wrappers and their unit models live in `cd7.sample_carrier`. Existing experiment-level container configuration helpers remain available.
- General `preflight.preflight(experiment_service)` only checks active acquisition state. It requires neither CD7, a live carrier service, nor a loaded experiment. It cannot establish that every hardware component is stationary.
- `cd7.procedures.preflight_cd7` separately checks expected live carrier, profile/inventory consistency, LiveScan template and normalized bottom properties. It never applies stage settings. Neither preflight inspects experiment XML or proves physical carrier placement.
- Direct CZEXP XML editing is unsupported by ZEISS and experimental. Python extras cannot remove files from a wheel; a separate distribution implements actual opt-in separation. The base wheel and `all` extra exclude the editing implementation. Every public modification/save operation warns with `ExperimentalXmlWarning` and carries `__experimental__ = True`.
- The optional package must be supplied locally until matching distributions are published. From the repository root: `pip install "./zen_api_utils[experimental]" ./zen_api_utils_experimental`, after installing a supported generated API wheel. No publishing was performed.
- Offline `WellPlate`, carrier-template parsing/comparison and acquisition-plan parsing remain general. Position models retain micrometers and unknown Z; the stage adapter converts explicitly to meters.
- No SmartMic source was modified. Project logging/resume policy, external Pixi analysis launchers and personal path discovery remain outside the utility package. A reusable LiveScan SetConfiguration wrapper remains deferred, as in the concept; the approved H07 copy demonstrates that supported RPC explicitly.

## Examples

All are under `python_examples`. The five `zenapi_utils_*.py` examples use
editable settings at the top of each file and a no-argument async `main()`.
Run them in a Python environment or IDE; in an async notebook, import the
example, configure its values, and use `await example.main()`. CD7 and
experimental XML CLI examples retain their `--help` arguments.

| Example | Behavior |
| --- | --- |
| `zenapi_utils_readonly.py` | General stage/Z/objective reads; no live carrier dependency |
| `zenapi_utils_focus.py` | Read Z by default; explicit bounded Z movement or SWAF |
| `zenapi_utils_definite_focus.py` | DF search with explicit seed/window; optional store/recall |
| `zenapi_utils_stage_motion.py` | Explicit independent speed/acceleration; optional partial-result acceptance |
| `zenapi_utils_acquisition.py` | Run one CZI experiment by server path; optional explicit shared-filesystem collection; retain owned ID for cleanup |
| `zenapi_cd7_utils.py` | CD7 LiveScan/live-carrier reads by default; guarded load/eject requires a calibrated JSON profile |
| `zenapi_experimental_czexp_edit.py` | Offline experimental XML modification, distinct output name, no acquisition |

## Validation

An isolated Python 3.13 environment was created under `/tmp`. Core and optional distributions were built and checked with Twine. Wheel contents were inspected to establish that direct CZEXP editing ships only in the optional wheel. All three supported generated API source releases are exercised by the offline matrix. Existing streaming tests use temporary local Zarr stores and a loopback gRPC fixture, not microscope hardware; their complete runs require execution outside this environment's restricted sandbox.

Complete offline suite on Python 3.13 (including experimental and existing streaming tests):

| Generated API release | Result |
| --- | --- |
| 2026.5.1 | 277 passed |
| 2026.7.1 | 277 passed |
| 2026.11.1 | 277 passed |

Ruff's E4/E7/E9/F checks and `git diff --check` passed. AST comparison confirmed original positional arguments/defaults for 52 existing public functions in modified modules. Base/experimental wheels and source distributions passed Twine checks. A local wheel installation and an offline pip resolution of `zen_api_utils[experimental]` succeeded. No package was published. The hardware status remains pending regardless of the offline test count.

The experimental editor also round-tripped SmartMic's real `zstack_LSM.czexp`, `stitch_region.czexp` and `positions_384.czexp` fixtures in temporary directories. Position, Z-stack and LSM crop edits were inspected through the existing parser. Existing unsupported carrier-geometry inference warnings remained visible; this does not validate ZEN execution.

## Deferred hardware validation

| Area | Required later validation |
| --- | --- |
| Units | Compare SWAF response with FocusService readback; verify live carrier thickness/skirt source units for each gateway version; record instrument/software provenance |
| Motion | Establish instrument limits and arrival tolerances, speed/acceleration support separately, permitted retraction, and optics settling |
| DF | Establish seed/approach and acceptable result windows per objective/carrier; test interface ambiguity; check store/recall and changes in carrier/container/objective |
| CD7 tray | Validate idle behavior, dry-optics transition, notifications, actual tray postconditions, objective changes after load and bottom-readiness timing |
| Acquisition | Validate path loading/caching, owned ID status/stop, server result naming and file completion; single-CZI helper intentionally rejects split output |
| Experimental XML | Inspect generated files in supported ZEN versions and validate actual positions, container links, absolute/relative stacks, crop/frame/sampling settings and advanced run-mode changes |
| Local diagnostics | Verify actual Windows log/options layouts, event timestamps/freshness and gateway executable version reading |

Calibrated profiles are supplied by the operator. The library does not discover or certify calibration from a nonempty profile identifier. A local session lock cannot exclude the ZEN GUI or another process. Timeouts and cancellation stop waiting; they do not prove that hardware stopped. Do not turn offline results into a claim of validated physical behavior.
