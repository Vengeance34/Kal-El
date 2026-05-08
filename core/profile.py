"""Persistent user profile — name, address style, persona, location."""
from __future__ import annotations

import json
from pathlib import Path

from ..config import config


def _path() -> Path:
    p = Path(config.aliases_path).parent / "profile.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


_DEFAULT = {
    "name": "",
    "address": "",            # overrides persona.address if set (e.g. 'Tony', 'sir')
    "persona": "jarvis",
    "city": "",               # used by weather / time fallbacks
    "voice": "",              # SAPI voice substring; overrides persona.voice_hint
}


def load() -> dict:
    p = _path()
    if not p.exists():
        return dict(_DEFAULT)
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        out = dict(_DEFAULT)
        if isinstance(data, dict):
            out.update({k: v for k, v in data.items() if k in _DEFAULT})
        return out
    except Exception:
        return dict(_DEFAULT)


def save(profile: dict) -> None:
    out = dict(_DEFAULT)
    out.update({k: v for k, v in profile.items() if k in _DEFAULT})
    _path().write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")


def update(**fields) -> dict:
    p = load()
    for k, v in fields.items():
        if k in _DEFAULT and v is not None:
            p[k] = v
    save(p)
    return p
