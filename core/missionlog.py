"""Append-only log of every tool call the agent executes. Persisted to disk."""
from __future__ import annotations

import datetime as _dt
import json
from collections import deque
from pathlib import Path

from ..config import config

_MAX = 300
_buffer: "deque[dict]" = deque(maxlen=_MAX)


def _path() -> Path:
    p = Path(config.aliases_path).parent / "missionlog.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def load() -> None:
    p = _path()
    if not p.exists():
        return
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, list):
            for item in data[-_MAX:]:
                _buffer.append(item)
    except Exception:
        pass


def record(tool: str, args: dict, result: str) -> None:
    _buffer.append(
        {
            "ts": _dt.datetime.now().isoformat(timespec="seconds"),
            "tool": tool,
            "args": args,
            "result": (str(result) or "")[:300],
        }
    )


def flush() -> None:
    try:
        _path().write_text(
            json.dumps(list(_buffer), ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except Exception:
        pass


def recent(limit: int = 15, tool: str = "") -> str:
    items = list(_buffer)
    if tool:
        items = [i for i in items if i["tool"] == tool]
    items = items[-max(1, min(limit, _MAX)):]
    if not items:
        return "No actions logged yet."
    lines = []
    for it in items:
        ts = it["ts"][11:19]
        a = it.get("args") or {}
        a_str = ", ".join(f"{k}={v!r}" for k, v in a.items())
        lines.append(f"{ts}  {it['tool']}({a_str})  → {it['result'][:80]}")
    return "\n".join(lines)
