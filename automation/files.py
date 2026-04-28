"""File system helpers."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def open_path(path: str) -> str:
    p = Path(os.path.expandvars(os.path.expanduser(path.strip())))
    if not p.exists():
        return f"Path not found: {p}"
    try:
        if sys.platform.startswith("win"):
            os.startfile(str(p))  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(p)])
        else:
            subprocess.Popen(["xdg-open", str(p)])
        return f"Opened {p}"
    except Exception as e:
        return f"Failed to open {p}: {e}"


def find_files(root: str, pattern: str, limit: int = 20) -> list[str]:
    base = Path(os.path.expanduser(root))
    if not base.exists():
        return []
    matches: list[str] = []
    for p in base.rglob(pattern):
        matches.append(str(p))
        if len(matches) >= limit:
            break
    return matches
