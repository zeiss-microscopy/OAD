"""Repository-local example resources, independent of the working directory.

Caller-supplied paths and ZEN server-side paths remain explicit settings.
Importing this module creates no directories or files.
"""

import os
from pathlib import Path

EXAMPLES_DIR = Path(__file__).resolve().parents[1]
CONFIG_DIR = EXAMPLES_DIR / "config"
# Relative overrides resolve beside the examples, independently of the cwd.
_data_root = Path(
    os.environ.get("ZEN_API_EXAMPLES_DATA_DIR", str(CONFIG_DIR / "data"))
).expanduser()
DATA_DIR = (
    _data_root if _data_root.is_absolute() else EXAMPLES_DIR / _data_root
).resolve()
MODELS_DIR = EXAMPLES_DIR / "ai_models"
OUTPUT_DIR = EXAMPLES_DIR / "output"


def require_file(path: str | Path) -> Path:
    """Validate an input before connecting or writing any output."""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(
            f"Required example input not found: {path}. Set ZEN_API_EXAMPLES_DATA_DIR "
            "to your downloaded/local example data folder, or edit the script's input setting. "
            "Example data is not downloaded automatically."
        )
    return path
