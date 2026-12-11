# ZEN API Utilities

Reusable, headless helpers for applications built on the generated `zen_api`
protobuf and gRPC package.

## Documentation Versions

This site's version dropdown selects `zen_api_utils` releases independently of
the [ZEN API documentation](https://zeiss-microscopy.github.io/OAD/).
The **Documented Version** page identifies the current utility snapshot.
Install an API version within the utility package's declared dependency range;
the two package version numbers do not need to match.

## Contents

The API reference includes connection and logging helpers, experiment and
acquisition-plan parsing, hardware helpers, stage and sample-carrier models,
workflow helpers, TCP/IP control helpers, and streaming utilities.

## Installation

Install a matching local `zen_api` wheel first, then install this package:

```powershell
pip install zen_api-<version>-py3-none-any.whl
pip install zen_api_utils-<version>-py3-none-any.whl
```

OME-Zarr support is optional:

```powershell
pip install "zen_api_utils[omezarr]"
```

## SmartMic integration in 0.3.0

The utilities add managed channel lifetime, opt-in RPC deadlines, verified
stage/focus and optics procedures, software autofocus, DefiniteFocus tracking,
owned experiment results, and read-only carrier-template inspection.
Existing general helper defaults and streaming behavior are retained.

The `zen_api_utils.cd7` subpackage provides CD7 live carrier, LiveScan, guarded
motion, tray workflows and local diagnostics. These operations need the relevant
services and instrument-calibrated limits, units, objective slots and focus
policy. General preflight checks acquisition state only; it does not establish
physical clearance. Offline validation does not qualify microscope behavior.

Direct CZEXP XML modification is unsupported by ZEISS and experimental. It lives
in the separate `zen_api_utils_experimental` distribution, excluded from the base
wheel and the `all` extra. Read-only parsing does not require that distribution.

From OAD's `ZEN-API` directory, after installing a compatible API wheel:

```powershell
python -m pip install "./zen_api_utils[experimental]" ./zen_api_utils_experimental
```

For downloaded matching wheels in one directory, use
`python -m pip install --find-links . "zen_api_utils[experimental]==0.3.0"`.
GitHub Releases are not a Python index; the optional wheel must be supplied
explicitly. OAD's manual `build_experimental` workflow checkbox produces a
separate Actions artifact, not an automatic release or PyPI publication.

Parts of these helpers adapt SmartMic by Michael Stebler at ETH Zurich (ScopeM),
under its MIT license. Original and third-party notices remain applicable.