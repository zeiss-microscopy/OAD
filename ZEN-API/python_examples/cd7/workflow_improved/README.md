# Improved CD7 workflow (C01)

This copy keeps the original workflow in `../workflow` available for comparison. It uses `zen_api_utils` for CD7 readiness, guarded well motion, verified optics, seeded focus and named acquisition. Hardware validation is pending.

Edit [workflow_config.py](workflow_config.py), then run [cd7_workflow.py](cd7_workflow.py) as a Python script or call its async `main()`. No command-line options are required. Install the same generated API, utility and CZI/image-analysis dependencies used by the original workflow.

## Required calibration

1. Copy `../../config/cd7_profile.template.json` to an instrument-specific JSON file and replace its null values with measured limits, units, dry/immersion slots, retraction, focus window and settling policy. Set `PROFILE_FILE` and `EXPECTED_CARRIER`; add expected material/thickness restrictions where required.
2. Set `EXPECTED_OPTOVAR_POSITION`. Every objective change preserves that optovar; startup refuses a different current position.
3. Supply `SURFACE_SEEDS_M` for every focus objective. Seeds and the profile's approach/window are specific to carrier, objective and optovar. Choose settings valid for every selected objective; if the objectives require different approach/window policies, this single-profile example needs a separate calibrated workflow.
4. Supply `IMAGING_OFFSETS_M` for the acquisition objective when SWAF is disabled or uses another objective. This is the calibrated displacement from detected surface to imaging focus; an intentional zero is valid.
5. Validate the instrument's dry-objective switching, retraction and refocus procedure before setting `DRY_TRAVEL_POLICY_CONFIRMED=True`. Review well list, experiment names, feature flags and stack range/interval. Keep installed experiment templates consistent with the chosen optics; the workflow checks optics after focusing.

The supplied settings deliberately leave calibration incomplete and fail before connection. The profile and confirmation describe operator-supplied policy; they are not proof of physical clearance.

## Per-well behavior

- Required CD7 preflight checks acquisition idle, live carrier, immersion inventory, LiveScan template and bottom readiness before the first move. `SHOW_ZSTACK_INFO` controls only optional diagnostics.
- Switch to the configured dry objective, then use guarded carrier travel. The guard continues to refuse immersion travel; it is not bypassed. Travel leaves Z retracted.
- Find the surface from an explicit seed for the focus objective. A fresh tracker after each move/optics change avoids stale focus state. Optional SWAF uses a bounded search plus independent meter readback from the focus drive.
- When acquisition uses different optics, find its surface again and apply its own imaging offset. A SWAF Z from another objective is not reused.
- Reuse one acquisition clone. Optional Z-stack modification uses supported RPCs and validates both endpoints. `MODIFY_ZSTACK=True` also works with `RUN_SWAF=False`, using the newly established per-well focus.
- Run the edited clone by ID and retain the actual returned CZI path. An uncertain acquisition requests a bounded stop of this ID; the workflow aborts rather than proceeding to another well.

This policy intentionally replaces direct immersion travel and stale-Z fallback with calibrated dry travel/refocus. It does not implement automatic immersion bridge preservation. There is no automatic focus/optics restoration after failure.

## Files and background analysis

Both workflows use `../common/analysis_queue.py`, `../common/image_analysis.py` and `../common/well_order.py`. Their analysis and optimizer behavior is retained; the old helper paths remain compatibility exports. File visibility/stable-size polling and analysis overlap later acquisitions. File readiness and final analysis drain have explicit timeouts; all owned tasks are awaited/cancelled on success, error and cancellation. A failed worker cannot leave `queue.join()` waiting indefinitely.

Set `USE_ZEN_OUTPUT_FOLDER_DIRECTLY=True` for best overlap. Otherwise completed owned files are moved into a unique run subfolder. A local move can briefly block, particularly across volumes. Paths reported by ZEN must be accessible on the script's computer; remote transfer is not provided. Missing files/timeouts/collisions remain errors. Only outputs returned by this run are collected.

CSV well labels come from the workflow's file-to-well mapping even if ZEN adjusts a requested basename. Analysis failure rows from the original worker remain visible. Cancelling an analysis task cannot interrupt CPU analysis already running in its thread; it performs no microscope operations.

No direct CZEXP XML mutation is used and the experimental extra is unnecessary. Validate the entire workflow later with real CD7 hardware before relying on its physical behavior.

Shared support lives in [../common](../common/README.md). The original and improved orchestrators retain their different motion/focus policies; hardware comparison remains pending.
