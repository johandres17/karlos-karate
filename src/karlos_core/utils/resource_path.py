from __future__ import annotations

import sys
from pathlib import Path


def resource_path(*parts: str) -> Path:
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
        candidate = base.joinpath(*parts)
        if candidate.exists():
            return candidate
        alt = Path(sys.executable).parent.joinpath(*parts)
        if alt.exists():
            return alt
        return candidate
    root = Path(__file__).resolve().parent.parent.parent
    return root.joinpath(*parts)


def icons_dir() -> Path:
    return resource_path("karlos_core", "resources", "icons")
