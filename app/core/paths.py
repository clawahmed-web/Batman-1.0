"""BATMAN portable installation paths; data stays beside its own executable."""
from __future__ import annotations

import os
import sys
from pathlib import Path

APP_ID = "Batman"
LEGACY_APP_IDS: tuple[str, ...] = ()
_SOURCE_ROOT = Path(__file__).resolve().parent.parent


def is_compiled() -> bool:
    return "__compiled__" in globals() or bool(getattr(sys, "frozen", False))


def app_dir() -> Path:
    return Path(sys.executable).resolve().parent if is_compiled() else _SOURCE_ROOT


def data_dir() -> Path:
    return app_dir()


def assert_isolated_install() -> None:
    """Refuse startup inside the known original MARK installation directory."""
    local = os.environ.get("LOCALAPPDATA")
    if local:
        mark = (Path(local) / "Mark-LVIII").resolve()
        root = data_dir().resolve()
        if root == mark or mark in root.parents:
            raise RuntimeError("BATMAN requires its own installation folder, outside MARK LVIII")


def resource(*parts: str) -> Path:
    base = Path(sys._MEIPASS) if getattr(sys, "_MEIPASS", None) else _SOURCE_ROOT
    return base.joinpath(*parts)


def data(*parts: str) -> Path:
    return data_dir().joinpath(*parts)


def config_dir() -> Path:
    return data("config")


def memory_dir() -> Path:
    return data("memory")


def api_keys_file() -> Path:
    return data("config", "api_keys.json")


def pip_install_argv(*packages: str) -> list[str] | None:
    if is_compiled():
        return None
    return [sys.executable, "-m", "pip", "install", *packages]


def missing_hint(package: str) -> str:
    if is_compiled():
        return f"This version of the app does not include '{package}'."
    return f"Install it with: pip install {package}"


def user_python() -> str | None:
    if not is_compiled():
        return sys.executable
    import shutil
    for name in ("python", "python3", "py"):
        found = shutil.which(name)
        if found and "WindowsApps" not in found:
            return found
    return None
