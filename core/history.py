"""Persist agent conversation history across sessions."""
from __future__ import annotations

import json
from pathlib import Path

from ..config import config

MAX_KEEP = 60  # cap to keep file small + LLM context manageable


def _path() -> Path:
    p = Path(config.history_path).expanduser()
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def load() -> list[dict]:
    p = _path()
    if not p.exists():
        return []
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return [m for m in data if isinstance(m, dict) and "role" in m and "content" in m]
        return []
    except Exception:
        return []


def save(history: list[dict]) -> None:
    try:
        trimmed = history[-MAX_KEEP:]
        _path().write_text(json.dumps(trimmed, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def clear() -> None:
    p = _path()
    if p.exists():
        try:
            p.unlink()
        except Exception:
            pass
