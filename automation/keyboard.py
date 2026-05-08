"""Keyboard automation — type text, press keys, hotkeys. Uses pyautogui."""
from __future__ import annotations

import time


def type_text(text: str, interval: float = 0.015, delay_before: float = 0.4) -> str:
    """Type text into the currently focused window."""
    if not text:
        return "Nothing to type."
    import pyautogui

    if delay_before > 0:
        time.sleep(delay_before)
    pyautogui.write(text, interval=interval)
    return f"Typed {len(text)} chars."


def press_key(key: str, presses: int = 1, delay_before: float = 0.1) -> str:
    """Press a single key (e.g. 'enter', 'tab', 'esc', 'down', 'f5')."""
    import pyautogui

    if delay_before > 0:
        time.sleep(delay_before)
    pyautogui.press(key, presses=presses)
    return f"Pressed {key}{'' if presses == 1 else f' x{presses}'}."


def hotkey(*keys: str, delay_before: float = 0.1) -> str:
    """Press a key combo, e.g. hotkey('ctrl', 'a')."""
    import pyautogui

    if delay_before > 0:
        time.sleep(delay_before)
    pyautogui.hotkey(*keys)
    return f"Pressed {'+'.join(keys)}."


def wait(seconds: float) -> str:
    """Pause execution. Useful between launching an app and typing into it."""
    time.sleep(max(0.0, min(seconds, 30.0)))
    return f"Waited {seconds}s."
