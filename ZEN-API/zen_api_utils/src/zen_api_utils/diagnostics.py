"""Optional local version diagnostics; no gateway calls or import side effects."""

import re
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path


def package_versions() -> dict[str, str | None]:
    """Read installed wheel identities; source-only checkouts may be unknown."""
    result = {}
    for name in ("zen_api", "zen_api_utils"):
        try:
            result[name] = version(name)
        except PackageNotFoundError:
            result[name] = None
    return result


def zen_app_version(log_path: str | Path) -> str | None:
    """Best-effort local ZEN log version; explicit path, bounded tail read."""
    try:
        with Path(log_path).open("rb") as stream:
            stream.seek(0, 2)
            stream.seek(max(0, stream.tell() - 65536))
            text = stream.read().decode("utf-8", errors="replace")
    except OSError:
        return None
    matches = re.findall(r'name="SoftwareVersion"\s+value="([^"]+)"', text)
    return matches[-1] if matches else None


def zen_api_gateway_version(executable: str | Path) -> str | None:
    """Best-effort local Windows executable version; pywin32 is optional."""
    try:
        import win32api

        info = win32api.GetFileVersionInfo(str(executable), "\\")
        ms, ls = info["FileVersionMS"], info["FileVersionLS"]
        return f"{ms >> 16}.{ms & 65535}.{ls >> 16}.{ls & 65535}"
    except Exception:
        # Optional local file/version diagnostics are explicitly best-effort;
        # pywin32 can raise platform-specific errors unrelated to OSError.
        return None
