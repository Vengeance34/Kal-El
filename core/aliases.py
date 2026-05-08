"""User-defined aliases — chains of natural-language steps the agent will run.

Stored as JSON at config.aliases_path. Each alias maps a name to a list of
sub-prompts that the agent runs in order, e.g.:

    "morning routine": [
        "open chrome",
        "go to gmail",
        "open spotify"
    ]
"""
from __future__ import annotations

import json
from pathlib import Path

from ..config import config


def _path() -> Path:
    p = Path(config.aliases_path).expanduser()
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def load() -> dict[str, list[str]]:
    p = _path()
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return {}
        return {str(k): [str(s) for s in v] for k, v in data.items() if isinstance(v, list)}
    except Exception:
        return {}


def save(aliases: dict[str, list[str]]) -> None:
    _path().write_text(json.dumps(aliases, indent=2, ensure_ascii=False), encoding="utf-8")


def add(name: str, steps: list[str]) -> str:
    name = name.strip()
    steps = [s.strip() for s in steps if s.strip()]
    if not name or not steps:
        return "Need a name and at least one step."
    data = load()
    data[name.lower()] = steps
    save(data)
    return f"Saved alias '{name}' ({len(steps)} step{'s' if len(steps) != 1 else ''})."


def remove(name: str) -> str:
    data = load()
    key = name.strip().lower()
    if key not in data:
        return f"No alias named '{name}'."
    del data[key]
    save(data)
    return f"Removed alias '{name}'."


def get(name: str) -> list[str] | None:
    return load().get(name.strip().lower())


def names() -> list[str]:
    return sorted(load())


def listing() -> str:
    data = load()
    if not data:
        return "No aliases yet. Try: alias morning = open chrome | open spotify"
    lines = []
    for k, steps in sorted(data.items()):
        lines.append(f"[bold]{k}[/bold]")
        for s in steps:
            lines.append(f"  → {s}")
    return "\n".join(lines)


def parse_definition(text: str) -> tuple[str, list[str]] | None:
    """Parse 'name = step1 | step2 | step3' or 'name: step1; step2'."""
    if "=" in text:
        name, _, body = text.partition("=")
    elif ":" in text:
        name, _, body = text.partition(":")
    else:
        return None
    sep = "|" if "|" in body else (";" if ";" in body else "\n")
    steps = [s.strip() for s in body.split(sep) if s.strip()]
    name = name.strip()
    if not name or not steps:
        return None
    return name, steps
