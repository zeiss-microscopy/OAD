# SmartMic integration concept for zen_api_utils

Status: design baseline, 27 November 2026. Implementation and deferred hardware validation are tracked in `smartmic-implementation-status.md`.

Integrate SmartMic's reusable functionality into the existing `zen_api_utils` modules. Keep existing public functions, positional arguments, default behavior and return types. Add a `zen_api_utils.cd7` subpackage for LiveScan and procedures that depend on CD7 behavior. General ZEN features should remain usable without importing or configuring CD7 services.

SmartMic mainly targets one Celldiscoverer 7. That origin does not make every helper CD7-specific: stage and focus control, objective inspection, software autofocus, experiment execution and offline experiment editing can serve other ZEN systems. Conversely, a generated client containing a service does not establish that a connected microscope implements it.

## Review scope and evidence

Reviewed the 22 Python modules at the SmartMic repository root, their public facade, relevant unit tests, the proof-of-concept pipeline call sites, `README.md`, `CLAUDE.md` and the hardware observations in `DEV_NOTES.md`. The four optional local documents listed in `CLAUDE.md` were absent in this checkout.

Compared those modules with the target package's hardware, experiment, compatibility and acquisition-plan utilities, its documented contracts and tests, and the locally supplied generated API packages `2026.5.1`, `2026.7.1` and `2026.11.1`.

Review baselines:

- SmartMic: `23dad7e734d32d0b0ea5cdbf324d7a888d6155e5`.
- ZEN_API: `0b67451c4df8033175b6f5afa72f4bf6abdcb9a4`; utility version `0.2.0`.
- SmartMic's README identifies its tested combination as ZEN 3.13, gateway 3.6.25262 and API stubs 2025.10.1. This is outside the target utility's supported API range. Observations from that combination must not become universal behavior.

The accompanying [function inventory](smartmic-function-inventory.csv) records every function and class definition in the 22 root modules, including nested helpers and methods, plus the facade's explicit re-exports. Each entry has a disposition, proposed destination, availability classification and source line. Tests and project pipelines are consumers, rather than additional library APIs to migrate.

## Availability classification

| Functionality | Proposed location | Availability |
| --- | --- | --- |
| Connection, call deadlines, experiment load/run/status/stop | `misc`, `experiment` | General ZEN API functionality; requires the relevant gateway RPCs. |
| XY/Z read and movement; speed and acceleration | `stage`, new `focus` | General, device-dependent. Use the current stage services. Speed and acceleration support must be handled separately. |
| Objective/optovar information and verified changes | `objective`, `changers` | General, device-dependent. Installed changer positions come from inventory. |
| DefiniteFocus search/store/recall and tracking | new `definite_focus` | Requires DefiniteFocus hardware and its service; not inherently CD7-only. Search strategy and acceptable Z ranges depend on the system. |
| Software autofocus | new `autofocus` | General ZEN acquisition feature when the SWAF service and suitable experiment are available. |
| Live carrier information and container navigation | `cd7.sample_carrier` | **CD7-specific:** GetInfo, GetCurrentContainer and MoveToContainer are labeled CD7-only by the supplied example. Experiment-level container configuration and offline metadata are separate, general use cases. |
| CZEXP metadata, position and region editing | existing read-only parser plus optional `zen_api_utils_experimental.czexp_editor` | Offline, reusable for supported XML layouts. LSM crop operations require the corresponding detector layout, not a CD7 specifically. |
| LiveScan configuration, tray eject, tray load and prescan | new `cd7.live_scan` | **CD7-only in this design.** Requires `zen_api.lm.live_scan.v1.LiveScanService`. This is sample handling, not live image streaming. |
| Guarded tray workflows and post-load carrier readiness | new `cd7.procedures` | **CD7-specific.** Combines LiveScan, idle checks, configured dry optics and carrier/focus invalidation. |
| Retraction before XY/container moves; immersion restrictions | new `cd7.motion` | **CD7 profile behavior.** Explicitly configured and verified for the particular instrument. Never added implicitly to general stage helpers. |
| Carrier bottom log checks and auto-immersion refill diagnostics | new `cd7.diagnostics` | CD7-oriented, local ZEN Windows files; version-sensitive and not gateway RPCs. |
| ZEN application log version, gateway executable version | new `diagnostics` | Optional local Windows diagnostics; remote clients may not have these files. Parsing text can run elsewhere. |
| Git/run records and external Pixi analysis launchers | application layer; optional later utilities | Reusable infrastructure, but not ZEN API functionality and not required for this integration. |

Use these distinctions in every new public docstring: supported hardware/services, units, side effects, return value and unsupported-operation behavior. Put `CD7 only — LiveScanService` prominently on LiveScan documentation and examples. Put `Requires DefiniteFocus` on DF functions rather than labeling them CD7-only.

## Preserve existing package contracts

The target already has useful public APIs. Reuse their implementation and models instead of copying similarly named SmartMic functions.

| Existing API | Integration decision |
| --- | --- |
| `misc.initialize_zenapi(config_file, grpc_config=None)` | Keep both arguments and the `(channel, metadata)` return. Add optional keyword-only deadline policy; retain current behavior when omitted. Add `open_zen_channel` as a closing context manager. |
| `misc.set_logging()` | Keep returning the shared Loguru logger without changing sinks. Do not replace it with SmartMic's logging configuration or modify stdout during import. |
| Four `objective.get_*_by_position` / `get_used_*_positions` helpers | Reuse unchanged. Add inventory-required lookup variants and immersion classification alongside them. |
| `changers.move_changers` and `move_changers_adv` | Preserve their best-effort dictionary contract, independent changer handling and cancellation propagation. Add a separate strict `set_optics_verified` procedure. |
| `stage.get_stageXY_position_simple` | Reuse for SmartMic's XY reads. Preserve `StageXYPosition`, spelling and units. |
| `stage.move_to_stageXY_position_simple` | Extend with optional keyword-only tolerance/readback options if needed. Defaults still perform the existing move and return `None`. No implicit Z retraction. |
| `stage.move_xyz` | Preserve movement order, `z_meter=None` behavior, returned actual `PosXYZ`, and nonmutation of the input. Add a separate guarded movement procedure for changed sequencing. |
| `stage.PosXYZ`, `AxisPositions`, `StageMark`, `parse_stage_marks` | Preserve all current models and conversions. Adapt SmartMic data at the boundary. |
| `experiment.load_experiment` | Continue loading a ZEN experiment name and returning its ID. A new path-specific helper can normalize a server path and delegate to it. |
| `experiment.run_experiment` | Add optional `output_name` while keeping the default call and `Path` result. Compose it with a separate result-collection helper for richer behavior. |
| `experiment.save_experiment`, `delete_czifile`, `get_configured_containernames` | Keep contracts, including existing boolean failure results. New strict functions must not silently alter them. |
| `sample_carrier.WellPlate` | Preserve this offline model, its allowed layouts, conversion methods and `__all__` entries. Keep CD7 live carrier helpers in the separate `cd7.sample_carrier` module. |
| `extract_czexp_plan.Position`, `TileRegion`, `positions_from_plan`, `load_experiment_positions` | Keep immutable models, micrometer coordinates, active-position indexing and missing values as `None`. Do not replace them with SmartMic's dictionary or zero-filled Z. |
| `ExperimentAcquisition`, `query_experiment_acquisition`, `load_experiment_acquisition` | Reuse the existing parser/export path. Do not create another acquisition metadata model with competing position semantics. |
| Cameras, filters, workflows, TCP/IP and streaming APIs | Retain. They have no SmartMic replacement to adopt. Keep streaming's experiment-ID ownership and incomplete-acquisition behavior. |

Extend a function when semantics remain the same. Add a function when behavior becomes stricter, changes movement sequencing, owns multiple services, or returns a different result model. No package-wide conversion from async to sync, Loguru to standard logging, or best-effort results to exceptions.

## Proposed package structure

All paths below are relative to `zen_api_utils/src/zen_api_utils`. Names marked new describe future work.

```text
misc.py                 extend connection setup; add closing context manager
stage.py                extend basic movement; add current SimpleStage motion controls
objective.py            extend inventory inspection and immersion classification
changers.py             add strict optics verification using shared move primitives
experiment.py           add load-by-path, named execution, status, stop, collection
sample_carrier.py       preserve WellPlate; shared offline name/template comparison
extract_czexp_plan.py    reuse parser; add explicit source-region provenance if needed
experiment_acquisition.py  reuse existing acquisition metadata
compatibility.py        reuse feature-scoped diagnostics
focus.py                new: Z reads and verified absolute movement
autofocus.py            new: SWAF search using an experiment ID or path helper
definite_focus.py       new: DF operations and stateful tracking
validation.py           new: finite values, times, indices and configured travel limits
preflight.py            new: general read-only run checks
diagnostics.py          new: optional version/local-file diagnostic entry points
cd7/
    __init__.py         new: lightweight; no discovery or connection on import
    profile.py          new: explicit instrument policy and unit overrides
    sample_carrier.py   new: CD7 live carrier reads and basic container navigation
    live_scan.py        new: CD7-only configuration and raw tray service operations
    motion.py           new: CD7 guarded stage/container movement
    procedures.py       new: guarded tray workflows and CD7 preflight composition
    diagnostics.py      new: carrier bottom and immersion log evidence
# Separate opt-in distribution, installed with [experimental]:
zen_api_utils_experimental.czexp_editor  unsupported direct XML editing
```

The dependency direction is `cd7 -> general helpers -> generated API`. General helpers must never import `cd7`. Offline metadata and XML editing must not import generated RPC clients. Avoid a large all-purpose controller and avoid duplicating SmartMic's three wrapper layers.

## Shared helpers and behavior

### Connections and deadlines

Port the closing context manager, finite timeout validation and caller-supplied deadline precedence into `misc`. Keep `grpc_config` forwarding. Reuse a channel within an async operation instead of opening another channel for each internal read or submove.

SmartMic's 60-second read and 300-second movement limits are starting policy values, not universally measured requirements. Offer them through an explicit `RpcTimeoutPolicy`; calls without that policy retain current behavior. A caller's explicit timeout or deadline wins. Preserve an explicit unlimited setting.

Determine streaming behavior by gRPC cardinality, with operation overrides for long acquisitions, rather than only matching `Register*` method names. The target streams also use `MonitorAllExperiments`. Tray calls get explicit, configurable operation deadlines; SWAF's server search timeout and client RPC deadline are separate controls. Cancellation and timeout stop waiting; they do not establish that hardware stopped. Do not automatically replay a timed-out movement or acquisition.

Configuration/TLS caching is optional. If introduced, track certificate changes as well as INI changes, or expose explicit invalidation. Do not share an event-loop-bound channel between separate synchronous `asyncio.run` calls.

### Stage and focus

Use `zen_api.hardware.v1.SimpleStageService` for XY position, movement, speed and acceleration. The unified `zen_api.hardware.v1.StageService` remains appropriate for axis-based operations and `AxisPositions`. The old `zen_api.lm.hardware.v2.StageService` imported by SmartMic is absent from every API release supported by the target package.

Reuse `FocusService` for Z. The existing package uses `lm.hardware.v1.FocusService`; a new adapter should deliberately select and test its generated namespace rather than changing existing imports globally.

Validate complete requests before any motion. Validate finite coordinates, boolean rejection, nonnegative finite tolerance, positive polling intervals, bounded retry counts and configured travel limits. Read actual device/instrument limits where available; profile limits must be explicitly supplied where the API cannot report them.

For verification, read back after successful calls as well as known not-reached errors. Accept only a configured position tolerance after an explicitly recognized recoverable failure. Permission, connection, unsupported-operation and unknown errors must propagate. An uncertain readback must not become success. Retry only after the prior operation's state has been resolved.

`set_stage_motion` should set speed and acceleration independently and report requested values, actual values and per-setting support/failure. Omitted settings remain unchanged; do not reset both to 100%. An explicitly requested speed cap cannot be reported as satisfied when only acceleration was changed. A caller may explicitly allow partial application. A partial failure should describe settings already applied.

### Objectives and changers

Reuse the current objective/optovar lookups; add required lookup helpers with useful errors. Validate both requested slots against inventory before moving either changer. Keep general immersion classification based on the reported enum; treat unspecified immersion conservatively when authorizing retraction. The known slot override belongs only to the configured instrument profile.

`set_optics_verified` should execute the requested changes, poll both positions with a monotonic deadline, wait a configurable settling period, and check again. Reuse internal movement primitives shared with `move_changers`; do not infer strict success from a best-effort dictionary containing errors. CD7 immersion removal delays and retries are profile policy. A slot readback and settling delay verify this procedure's conditions; they do not prove every internal acquisition setting has settled.

### Autofocus and DefiniteFocus

Add explicit DF `find_surface`, `store_focus` and `recall_focus` operations. Store only when requested and only after a successful search. Return a typed `FocusResult` with `z_m` and `attempts`; raise `FocusSearchFailed` after exhausted allowed retries. Add SWAF using a loaded experiment ID, plus a path convenience helper that reuses experiment loading.

Keep the general `DefiniteFocusTracker` independent of CD7 tray loading and Windows logs. It should accept configured search bounds/start strategy and optional carrier/state providers. Track carrier/container/objective changes and invalidate the previous surface. Keep SmartMic's documented `reset()` behavior, which clears surface/carrier state while retaining the consecutive-failure count, unless a distinct full-reset method is explicitly introduced.

For CD7 immersion use, require a calibrated seed and permitted approach window. SmartMic's own `DEV_NOTES.md` reports that the current `last_surface - 100 um` approach can lock onto the wrong glass interface on the 50x lens. Do not promote that heuristic as safe or treat a positive Z as proof of the correct interface. Reject implausible results against a configured expected surface/window. The measured 50x offsets are evidence for that instrument, not defaults for every CD7.

### Experiments and output files

Add `load_experiment_from_path`, `run_experiment_from_path`, `get_running_experiment_status`, `is_microscope_busy` and `stop_experiment` in `experiment.py`. Path loading should reuse `load_experiment`, removing only a terminal `.czexp` suffix. Keep the Load-by-path workaround for tiled experiments as documented behavior of the tested ZEN combination, with current-version integration coverage.

Separate server paths from client paths. ZEN resolves experiment and output paths on its Windows host; the Python client may run remotely. A path-loading helper must not reject a valid server path because `Path.exists()` fails on the client. Allow an explicit shared-filesystem resolver for local validation and result collection; use Windows path semantics for Windows server paths.

Keep the legacy `run_experiment` return as `Path`. For the new orchestration helper, use a new `ExperimentResult` containing `experiment_id`, the raw `server_image_path`, and an optional verified `local_image_path`. A SmartMic adapter can translate the local path into its `exp_result_path` dictionary key.

Result naming and collection must check both ZEN's source namespace and the destination, use a unique run name, handle collisions without overwriting, and verify the expected result exists before returning a local path. Multi-file/split-scene acquisitions require an explicit multi-result contract; the initial single-CZI helper should reject known split output rather than claim complete collection. Cross-volume collection can use copy-verify-remove of the owned source file.

**Never copy SmartMic's directory-wide CZI cleanup.** Collection may move/remove only files whose ownership is established for this acquisition. Existing unrelated CZI files must survive both successful and failed acquisitions.

Status should preserve the distinction between idle, running and failed/unavailable queries. Treat an idle status such as `FAILED_PRECONDITION` only according to the verified RPC context. Stop using an explicit experiment ID, retained by the caller or run object. Provide any empty-ID active-experiment stop as a separately explicit, tested mode. Do not use a process-global last-started ID. An accepted Stop response is not confirmed completion; expose optional bounded waiting for the owned experiment to become idle.

### Carrier information and offline metadata

Add `cd7.sample_carrier` with `get_sample_carrier_info`, `get_sample_carrier_name`, `get_current_container` and basic `move_to_container`. The supplied `zenapi_sample_carrier_CD7.py` labels these live operations CD7-only. The same generated service also has experiment-level container configuration operations, which must be classified separately. Return an immutable snapshot for live carrier data; keep it separate from the offline `WellPlate` geometry model. Treat `NOT_FOUND` from current-container queries as unknown, while propagating other failures. Validate zero-based row/column indices against known carrier dimensions before moving.

Put CD7 retraction, immersion refusal, settling and tracker reset in `cd7.motion.move_to_container` and `move_stage_to_new_xy_position`. The basic live CD7 navigation primitive should not silently introduce those additional retraction assumptions. On the tested CD7 insert, `GetCurrentContainer` consistently returns `NOT_FOUND`; that is an instrument observation and cannot serve as a verification method.

Reuse `extract_czexp_plan` for active positions, block selection and geometry. SmartMic's source-region index includes disabled regions; the target's scene index counts active positions within the selected block. Preserve the target convention. If source provenance is needed, add an optional `source_region_index` field through a deliberate schema revision or an external mapping; never reinterpret `scene_index`. Keep missing Z as unknown until a movement policy explicitly resolves it.

Add offline carrier template extraction and comparison that distinguishes slide template, enclosing insert and container. SmartMic correctly notes that a file can describe a slide without identifying the enclosing insert or slot. A missing or ambiguous comparison must remain unknown. Keep unit conversion explicit and do not claim that offline template data proves the carrier physically loaded in ZEN.

## CD7-specific functions

### LiveScan service wrappers

`cd7.live_scan` should initially expose:

- `get_live_scan_configuration(service)` and `format_live_scan_configuration(configuration, carrier=None)`.
- `eject_tray(service, *, timeout_s=...)` and `load_tray_and_prescan(service, *, timeout_s=...)` as documented raw service operations.
- A future `set_live_scan_configuration` can use the generated `SetConfiguration` RPC. This is an additional feature: SmartMic does not implement it. Defer it from the initial SmartMic migration.

Retain all 11 current configuration fields: `sample_holder_template`, `live_scan_detection`, `measure_bottom_thickness`, `determine_bottom_material`, `create_carrier_overview`, `read_barcodes`, `use_left_barcode`, `use_right_barcode`, `automatic_live_scan_calibration`, `refractive_index`, `material`.

Raw functions return notifications without discarding them and are explicitly documented as unguarded. A successful transport response with notifications is not necessarily full workflow success. Preserve notification text; a guarded procedure must report its postconditions and fail on failed verified postconditions rather than guessing notification severity from substrings.

Use existing `api_capabilities`/`api_operation` guards at the affected feature boundary. Missing generated symbols or server `UNIMPLEMENTED` should identify the CD7 LiveScan feature. Authentication, connection failures and other RPC statuses retain their identity. Imports and stub presence alone are not a hardware capability probe; do not probe support by ejecting or loading a tray.

### Guarded CD7 workflows

`cd7.procedures.eject_tray` should check idle state, invalidate supplied focus state before movement, confirm a configured dry objective if immersion is active, and then invoke raw LiveScan eject. Do not issue an independent hardcoded Z=0 move; SmartMic reports that ZEN handles retraction during eject.

`cd7.procedures.load_tray_and_prescan` should check idle state, invalidate focus/carrier state, load with an explicit deadline, wait for stable valid bottom properties when the configured workflow requires DF, and read back carrier, optics and focus state. A tray load can change the objective; never imply that the previous optics were restored. Failure after load must report that the tray has already moved.

Both procedures require exclusive run ownership. An idle check is a point-in-time observation and cannot prevent another process or the ZEN GUI from starting work. Serialize operations within a controller/application session and document the remaining external-client race; the current API does not provide a demonstrated atomic check-and-tray-move operation.

Keep generic preflight read-only and limited to acquisition state, with no sample-carrier dependency. Add an explicit CD7 preflight composition for expected carrier, validated DF bottom, profile/inventory consistency and LiveScan configuration. Stage-motion changes belong in a separate apply step. An unexpected required condition raises `PreflightFailed`; optional diagnostics may return unknown or warnings. This avoids SmartMic preflight's mixture of checks and persistent device settings.

### CD7 profile and diagnostics

Supply an explicit `Cd7Profile` rather than global constants. It should describe the calibrated travel bounds, objective overrides, dry objective for eject, retraction policy, autofocus approach restrictions, unit overrides, operation deadlines and optional local log paths. Identify the instrument and verified software combination.

SmartMic's example configuration contains immersion slot 4, dry eject objective slot 2, objective positions 1–4, optovar positions 1–3, X 0–0.12 m, Y 0–0.09 m and Z -0.01–0.01 m. Preserve these as attributed example observations only; do not ship them as universal CD7 limits or a complete collision model.

Move `carrier_bottom`, `check_carrier_for_df` and `wait_for_df_bottom` to CD7 workflow/diagnostic code. Compare positive, finite thickness and expected material, and require two stable readings after loading where applicable. Diagnostic evidence from a ZEN log must include source path, event timestamp and software/profile context; a rotated or stale log must not be represented as current hardware truth. Missing diagnostics remain unknown, not affirmative validation.

Keep auto-immersion settings read-only. The user options file and last service options event can disagree. Do not present reading either file as API control of refill or as a replacement for current carrier readiness. Make local Windows file access optional, lazy and separate from portable text parsers.

## Units and version compatibility

| Boundary | Target contract | Integration rule |
| --- | --- | --- |
| XY/Z movement and focus results | Meters | Use `_m` attributes for new results; convert only at a named boundary. |
| Existing acquisition-plan positions and tile dimensions | Micrometers | Preserve parser models and dataframe columns. Use an explicit adapter to `PosXYZ` for movement. |
| SWAF `focus_position` | Current generated API says meters | SmartMic labels it micrometers and multiplies by `1e-6` in its synchronous wrapper. Resolve against measured focus readback for each supported server combination. Never blindly preserve that conversion. |
| Live carrier `thickness` | Current generated API says meters | SmartMic observes raw micrometers on its older CD7 gateway. Keep raw data and normalization provenance; permit a calibrated profile override. Do not guess units from magnitude. |
| Live carrier `skirt` | Current generated API says meters | SmartMic's micrometer interpretation is explicitly unconfirmed. Preserve raw value; require verified conversion before using it in a physical calculation. |
| CZEXP region X/Y/Z versus Z-stack distances | Field-specific | SmartMic records region coordinates in micrometers but nested Z-stack `Distance/Value` in meters despite a displayed unit label. Verify actual layouts with fixtures; a single global XML multiplier is incorrect. |
| Container indices, changer positions and XML shape IDs | Distinct conventions | Containers are zero-based; changer slots follow inventory; `TemplateShapeId` row-column text is one-based. Convert only at the respective boundary. |

Reuse `compatibility.py`; do not create a second generic capability/error framework. Retain the declared `zen_api>=2026.5.1,<=2026.11.1` range and CI matrix. Feature presence tests are necessary but do not prove units, valid signatures or server behavior. No attempt to support the 2025.10.1 wheel should be hidden inside this integration; that would be a separate compatibility decision.

For a verified override, record installed client version, server/gateway identity, instrument ID, raw value, source unit and normalized value. If a new guarded workflow cannot establish the units or required state, refuse to proceed with that workflow; keep diagnostic inspection available.

## Offline experiment editing

Port direct CZEXP editing into the separate `zen_api_utils_experimental` distribution, enabled by the `[experimental]` extra. Python extras cannot exclude files from a wheel, so the ordinary utility wheel must not contain the editing implementation. Every public XML modification/save function must be labeled experimental and emit the unsupported/use-at-your-own-risk notice. Read-only parsing remains in the base package. This follows the user clarification during implementation. Reuse the existing parser's block selection and activation conventions, rather than maintaining two divergent XML readers. Explicitly select an acquisition block/region; never change an embedded SWAF experiment or an unrelated acquisition block through an unscoped `.iter()` search.

The useful additions cover:

- Load/save with atomic replacement and unique temporary files.
- Focus-strategy inspection, runnable tile checks, and `CurrentZ` versus `FixedZ` validation.
- Single-position add/update/clear; stitching-region center, name and container-link retargeting.
- Z-stack first/last/interval updates with explicit absolute/relative semantics.
- LSM field-of-view/frame/sampling edits and fitting a stack to a target box.
- Optional run-mode lock, maximum scan speed and explicit user sampling mode.

Make edits transactional in memory: validate the full request, mutate a copy, validate the result and save only on success. Reject nonfinite or negative dimensions, nonpositive interval, invalid region indices, unsupported detectors and conflicting stack modes. Use device/template frame constraints instead of universal 32–5120 limits. Report requested versus clamped FOV/frame values; do not silently expand acquisition settings.

Preserve unknown XML fields and untouched blocks. Reparse written output through `extract_czexp_plan` and compare the intended changes, including activation and container identity. LSM functions are detector-specific; keep them out of generic CD7 tray modules. Treat run-mode changes as explicit advanced options because they disable ZEN optimization/adaptation flags.

## Review findings to address before porting

Source locations below refer to the pinned SmartMic checkout unless a target path is given. These findings concern integration readiness, not a claim that the existing instrument's observed behavior is invalid.

| Line(s) | Category | Finding | Suggestion |
| --- | --- | --- | --- |
| `MS_zenapi_stage_LM.py:45–54` | Compatibility, high | Imports seven stage symbols from `lm.hardware.v2` that are absent from all three target-supported API releases. | Adapt position, motion and settings to `hardware.v1.SimpleStageService`; test the real generated request classes. |
| `MS_zenapi_swaf.py:95–99`; `MS_CD7_devices.py:328–334` | Units, high | SWAF is interpreted as micrometers and converted again; target generated response documentation specifies meters. | Establish the server contract using Z readback, then normalize once. |
| `MS_zenapi_sample_carrier.py:48–54`; `MS_definite_focus.py:91–94` | Units, high | Carrier thickness is used as micrometers despite the generated meter contract; skirt units are unconfirmed. | Explicit instrument/version unit policy and raw-value provenance. |
| `MS_zenapi_experiment_methods.py:155–190` | Data integrity, high | Result collection deletes every other CZI in the default output folder and can return a nonexistent source path. | Collect only owned files; validate actual output; retain unrelated data. |
| `MS_definite_focus.py:345–376`; `DEV_NOTES.md:82–90` | Focus correctness, high | Adaptive starts below the last surface can select the wrong interface on the 50x immersion lens, as the notes acknowledge. | Profile-specific approach bounds, calibrated seed and plausibility checks; disable blind/full-range fallback under immersion. |
| `MS_zenapi_objectivechanger.py:303–306` | Validation, high | Requested slot lookup occurs after sending the movement RPC. | Validate all requested inventory positions before any movement. |
| `MS_zenapi_focus.py:133–189`; `MS_CD7_devices.py:205–225,494–515` | Error handling | Broad retry paths can retry permission, connection or unknown physical-state errors. | Retry only classified failures after resolving state; retain cancellation and original causes. |
| `MS_zenapi_stage_LM.py:172–181`; `MS_CD7_procedures.py:201–225` | Contract | Speed failure is deliberately tolerated even when a speed cap was explicitly requested; preflight documentation can imply that all requested throttles are required. | Keep settings independent but report partial application explicitly and let callers require a specific setting. |
| `MS_CD7_devices.py:551–556`; `MS_definite_focus.py:282–301` | Validation | Several time, margin and tracker arguments use comparisons that do not exclude NaN/infinity or bool. | Shared finite numeric/type/range validation before any RPC. |
| `MS_zenapi_experiment_methods.py:322–350` | Ownership | Stop uses a global last-started ID or an unverified empty-ID fallback. | Explicit per-run experiment ID and separately tested active-stop mode. |
| `MS_czexp_metadata.py:44–121`; target `extract_czexp_plan.py:500–595` | Data model | Source and target scene indices count different populations; source also substitutes zero for missing Z. | Preserve target semantics and missing values; add explicit source provenance when needed. |
| `MS_czexp_editor.py:690–717,874–969` | Correctness | Stack setters do not comprehensively validate bounds/step; box fitting writes coordinates directly and bypasses `_require_position`. | Validate all geometry and expected mode before mutation; enforce configured limits only when intentionally planning for a specific instrument. |
| `MS_zen_logs.py:150–159`; `tests/unit/test_zen_logs.py:158–213` | Portability | User-options path filtering assumes backslashes; two selected tests fail with POSIX fixture paths. | Separate Windows path interpretation from filesystem access and test portable text parsers explicitly. |
| `MS_logging.py:52–66`; `MS_run_log.py:42–88`; target `misc.py:22–25` | Package conventions | SmartMic configures handlers/stdout, while the target deliberately leaves logging configuration to the application. | Reuse target Loguru behavior; any run sink is explicit and removes only its own resources. |

Verdict: **needs rework before a direct port**. The functional ideas are valuable; adapters and instrument policies are required to fit the current utility package.

## Delivery phases and acceptance criteria

1. **Compatibility foundation and shared reads.** Preserve the public API baseline; add connection context/deadline policy, validation, objective inspection and stage adapters. Live carrier reads are part of the CD7 phase. Acceptance: unchanged default calls and return types; no CD7 or optional Windows dependency at general import boundaries; real generated request tests on all three supported wheels.
2. **Shared acquisition and verified movement.** Add named/path experiment execution, owned result collection, status/stop, focus/SWAF/DF and strict optics verification. Acceptance: no unrelated deletion or overwrite; explicit run ownership; verified units; cancellation/timeout behavior; unchanged legacy best-effort helpers and streaming integrity.
3. **CD7 functions.** Add explicit instrument profiles, LiveScan raw wrappers, guarded tray/movement procedures and optional carrier/immersion diagnostics. Acceptance: busy refusal sends no motion RPC, dry-optics failure prevents eject, trackers invalidate before movement, unsupported features are diagnosed, and post-load state is reported accurately. Test on a CD7; a generic ZEN system should still use the shared modules without LiveScan support.
4. **Offline editing.** Port CZEXP modifications with explicit block scope and validation. Acceptance: round-trip fixtures for position arrays, stitched regions, embedded SWAF, multi-block experiments, both Z-stack modes and LSM crops; unknown fields preserved; invalid requests leave input and destination unchanged.
5. **Examples and migration.** Provide a generic ZEN example and a separately labeled CD7 example. Keep SmartMic's synchronous facade in SmartMic initially; it can delegate to these async utilities through thin adapters. If later added to the utility package, a sync facade must own channel/event-loop lifetime and report a clear error inside an active event loop. Do not make sync wrappers a prerequisite for shared helpers.

General runtime tests must use fake service boundaries and temporary files, not real hardware. Retain opt-in hardware tests. Hardware acceptance should establish physical units, valid motion limits, DF interface behavior, objective settling and LiveScan postconditions for the actual gateway/instrument combination. Mocked tests cannot establish these properties.

Preserve the original ETH Zurich/ScopeM MIT attribution and applicable ZEISS per-file notices in derivative implementations. Do not copy personal filesystem paths, config tokens or SmartMic's automatic `sys.path` discovery into the utility package. External analysis launchers, project resume policy and experiment-specific constants stay with their applications; generic run provenance can be proposed separately after core integration.

## Original review checks before implementation

- AST inventory: 183 top-level functions, 12 classes, 8 direct methods and 12 nested functions in the 22 SmartMic root modules; facade re-exports are recorded separately in the CSV.
- Static generated-symbol comparison: 39 distinct imported `zen_api` symbols checked per supported release; seven old stage symbols are absent in each release. This checks source presence, not RPC compatibility.
- Existing offline tests: `tests/unit/test_czexp_editor.py`, `test_zen_logs.py`, `test_run_log_metadata.py`: **175 passed, 2 failed, 1 skipped** on Linux. Both failures concern Windows-path assumptions in log tests; the skip requires a local ZEN log. Tests were run without hardware access or source changes.
- Full SmartMic RPC/unit and target package runtime suites were not run: this environment lacks `grpclib`, `betterproto`, `loguru`, `pydantic` and `numpy`. No dependencies were installed for this documentation review.
- No gateway or hardware validation was performed. No package implementation, dependency range or generated API source was changed.
