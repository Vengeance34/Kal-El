"""Window management — minimize, maximize, close, switch, snap. Windows-first."""
from __future__ import annotations

import os
import time

# All actions assume pyautogui is installed.

_VALID_ACTIONS = {
    "minimize",      # win+down (or alt+space then n)
    "maximize",      # win+up
    "restore",       # win+down (when maximized) — same key
    "close",         # alt+f4
    "next_window",   # alt+tab
    "prev_window",   # alt+shift+tab
    "show_desktop",  # win+d
    "snap_left",     # win+left
    "snap_right",    # win+right
    "task_view",     # win+tab
    "switch_desktop_left",   # ctrl+win+left
    "switch_desktop_right",  # ctrl+win+right
    "new_desktop",   # ctrl+win+d
    "fullscreen",    # f11
}


def window(action: str) -> str:
    """Perform a window-management action via keyboard shortcut."""
    a = (action or "").strip().lower().replace(" ", "_").replace("-", "_")
    if a not in _VALID_ACTIONS:
        return f"Don't know how to '{action}'. Try one of: {', '.join(sorted(_VALID_ACTIONS))}"
    import pyautogui

    time.sleep(0.05)
    if os.name != "nt":
        # Non-Windows fallbacks (best-effort)
        if a == "close":
            pyautogui.hotkey("alt", "f4")
        elif a == "next_window":
            pyautogui.hotkey("alt", "tab")
        elif a == "prev_window":
            pyautogui.hotkey("alt", "shift", "tab")
        elif a == "fullscreen":
            pyautogui.press("f11")
        else:
            return f"'{action}' isn't supported on this OS."
        return f"{a} done."

    # Windows shortcut map
    actions = {
        "minimize": ("win", "down"),
        "maximize": ("win", "up"),
        "restore":  ("win", "down"),
        "close":    ("alt", "f4"),
        "next_window": ("alt", "tab"),
        "prev_window": ("alt", "shift", "tab"),
        "show_desktop": ("win", "d"),
        "snap_left":  ("win", "left"),
        "snap_right": ("win", "right"),
        "task_view":  ("win", "tab"),
        "switch_desktop_left":  ("ctrl", "win", "left"),
        "switch_desktop_right": ("ctrl", "win", "right"),
        "new_desktop": ("ctrl", "win", "d"),
        "fullscreen": ("f11",),
    }
    keys = actions[a]
    if len(keys) == 1:
        pyautogui.press(keys[0])
    else:
        pyautogui.hotkey(*keys)
    return f"{a.replace('_', ' ')} done."


def list_windows() -> str:
    """List visible window titles (Windows + macOS via psutil-equivalent libs).
    On Windows uses pygetwindow; otherwise returns a hint."""
    try:
        import pygetwindow as gw  # type: ignore

        titles = [w.title for w in gw.getAllWindows() if w.title.strip()]
        if not titles:
            return "No visible windows."
        return "\n".join(f"- {t}" for t in titles[:30])
    except Exception:
        return "(install pygetwindow to list windows: pip install pygetwindow)"


def focus_window(title_substring: str) -> str:
    """Bring the first window whose title contains the substring to the front."""
    try:
        import pygetwindow as gw  # type: ignore

        sub = title_substring.strip().lower()
        for w in gw.getAllWindows():
            if sub and sub in w.title.lower():
                try:
                    if w.isMinimized:
                        w.restore()
                    w.activate()
                    return f"Focused: {w.title}"
                except Exception as e:
                    return f"Couldn't focus '{w.title}': {e}"
        return f"No window matching '{title_substring}'."
    except Exception:
        return "(install pygetwindow: pip install pygetwindow)"
