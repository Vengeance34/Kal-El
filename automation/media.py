"""Media key control via pyautogui (uses OS-level virtual key codes)."""
from __future__ import annotations

_VALID = {
    "play": "playpause",
    "pause": "playpause",
    "playpause": "playpause",
    "toggle": "playpause",
    "next": "nexttrack",
    "skip": "nexttrack",
    "previous": "prevtrack",
    "prev": "prevtrack",
    "back": "prevtrack",
    "stop": "stop",
}


def media(action: str) -> str:
    """Send a media key. action: play | pause | next | previous | stop"""
    a = (action or "").strip().lower()
    key = _VALID.get(a)
    if key is None:
        return f"Unknown media action '{action}'. Try: play, pause, next, previous, stop."
    import pyautogui

    pyautogui.press(key)
    return f"Media: {a}."
