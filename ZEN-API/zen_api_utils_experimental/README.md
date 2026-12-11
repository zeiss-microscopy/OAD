# Experimental ZEN XML editing

**Experimental: direct modification of ZEN experiment XML is not officially
supported by ZEISS. Use these functions at your own risk. Validate generated
files in ZEN and on the intended instrument before acquiring data.**

>Importantly, this module does not validate the physical safety of any generated
acquisition plan.
>Potential collisions, sample damage, or other hazards must be evaluated by the user.

Validate every generated file in ZEN and on the intended instrument before
acquisition. Offline structural validation cannot establish physical safety.

This separate distribution is an explicit opt-in. The ordinary `zen_api_utils`
wheel does not contain direct CZEXP editing code. Its read-only experiment parsing
remains available without this package. The `all` extra does not enable
experimental features.

After installing a supported generated `zen_api` wheel, install both local
projects from OAD's `ZEN-API` directory:

```bash
python -m pip install "./zen_api_utils[experimental]" ./zen_api_utils_experimental
```

For matching downloaded wheels in one directory, use
`python -m pip install --find-links . "zen_api_utils[experimental]==0.3.0"`.
The API and experimental wheels must be present there unless already installed.
GitHub artifacts/releases are not a Python index. No package is published to
PyPI by this repository's workflow.

```python
from zen_api_utils_experimental.czexp_editor import CzexpEditor

editor = CzexpEditor.from_file("base.czexp", block_index=0)
editor.set_position(0.01, 0.02, 0.001, position_index=0)  # meters
editor.save("new-experiment.czexp")  # refuses to overwrite by default
```

Every public modification/save operation emits `ExperimentalXmlWarning` and
is marked `__experimental__ = True`. Read-only inspection does not emit it.
Edits validate a copy before changing editor state; failed edits leave the
editor unchanged. Save uses a unique temporary file and reparses through the
base acquisition-plan parser. Unknown fields, other acquisition blocks and
embedded autofocus experiments are preserved. These checks cannot establish
that a generated experiment is physically safe or executable on every ZEN
version.

Only supported active-block XML layouts are accepted. LSM crop edits require
explicit frame bounds when the template does not supply them. They do not
apply to arbitrary camera or detector settings. Field-specific XML units and
`CurrentZ`/`FixedZ` semantics remain explicit.

Build tooling defaults to **not building this package**. From the repository
`ZEN-API` directory, explicitly select it with:

```bash
python packaging/build_utils_packages.py --include-experimental
```

On PowerShell use `./zen_api_utils/build_package.ps1 -IncludeExperimental`.
Both base and optional distributions are checked; optional outputs are written
to `zen_api_utils_experimental/dist`. Version compatibility is validated in both
directions before building. The base `all` extra still excludes experimental
editing.

In **Deploy ZEN API docs and build packages**, check **build_experimental** on a manual Run workflow
dispatch to install/test/build/upload this package. The checkbox defaults to
false; ordinary builds never enable it implicitly. A checked run produces
an independent Actions artifact, not an automatic experimental release or PyPI
publication. Direct `python -m build ./zen_api_utils_experimental` is also an
explicit build, but bypasses the paired-version validation in the helper.

See the [OAD build and release guide](../README.md#documentation) and the
[integration status](../zen_api_utils/design/smartmic-implementation-status.md)
for the pending hardware-validation record. This version requires
`zen_api_utils>=0.3.0,<0.4`.
