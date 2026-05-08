"""Quick notes — append-only text store. Lives at ~/.neojarvis/notes.json."""
from __future__ import annotations

import datetime as _dt
import json
from pathlib import Path

from ..config import config


def _path() -> Path:
    p = Path(config.aliases_path).parent / "notes.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def _load() -> list[dict]:
    p = _path()
    if not p.exists():
        return []
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return []


def _save(items: list[dict]) -> None:
    _path().write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")


def add_note(text: str) -> str:
    text = text.strip()
    if not text:
        return "Empty note — nothing saved."
    items = _load()
    items.append(
        {"text": text, "ts": _dt.datetime.now().isoformat(timespec="seconds"), "done": False}
    )
    _save(items)
    return f"Noted ({len(items)} total)."


def list_notes(only_open: bool = False, limit: int = 20) -> str:
    items = _load()
    if only_open:
        items = [n for n in items if not n.get("done")]
    if not items:
        return "No notes yet."
    out = []
    for i, n in enumerate(items[-limit:], start=max(1, len(items) - limit + 1)):
        mark = "✓" if n.get("done") else "•"
        ts = n.get("ts", "")[:16].replace("T", " ")
        out.append(f"{i:>3}. {mark} [{ts}] {n['text']}")
    return "\n".join(out)


def mark_done(index: int) -> str:
    items = _load()
    i = int(index) - 1
    if i < 0 or i >= len(items):
        return f"No note #{index}."
    items[i]["done"] = True
    _save(items)
    return f"Marked #{index} done."


def delete_note(index: int) -> str:
    items = _load()
    i = int(index) - 1
    if i < 0 or i >= len(items):
        return f"No note #{index}."
    removed = items.pop(i)
    _save(items)
    return f"Deleted: {removed['text'][:60]}"


def clear_notes(only_done: bool = False) -> str:
    items = _load()
    if only_done:
        kept = [n for n in items if not n.get("done")]
        removed = len(items) - len(kept)
        _save(kept)
        return f"Removed {removed} done note(s)."
    _save([])
    return f"Cleared all {len(items)} note(s)."
