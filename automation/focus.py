"""Focus mode — closes/minimizes distracting apps so you can deep-work.

Conservative by default: minimizes tier-3 distractions (browsers stay open
because they're often work-related; we minimize them instead of killing).
"""
from __future__ import annotations

import psutil

# Apps to outright terminate when focus is engaged.
KILL_LIST = {
    "Spotify.exe", "Discord.exe", "Telegram.exe", "WhatsApp.exe",
    "Slack.exe", "Steam.exe", "EpicGamesLauncher.exe",
}

# Window-title substrings considered distracting and minimized.
DISTRACT_TITLES = (
    "youtube", "netflix", "twitter", " x.com", "instagram",
    "facebook", "reddit", "tiktok", "twitch",
)


def _kill_known() -> tuple[int, list[str]]:
    killed: list[str] = []
    for proc in psutil.process_iter(attrs=["pid", "name"]):
        try:
            if proc.info.get("name") in KILL_LIST:
                proc.terminate()
                killed.append(proc.info["name"])
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return len(killed), killed


def _minimize_distracting() -> int:
    """Minimize visible windows whose title contains a distracting keyword."""
    try:
        import pygetwindow as gw  # type: ignore
    except ImportError:
        return 0
    n = 0
    for w in gw.getAllWindows():
        try:
            title = (w.title or "").lower()
            if not title.strip():
                continue
            if any(d in title for d in DISTRACT_TITLES):
                w.minimize()
                n += 1
        except Exception:
            continue
    return n


def engage(notify=None) -> str:
    n_killed, killed = _kill_known()
    n_min = _minimize_distracting()
    if notify and (n_killed or n_min):
        notify(f"Focus mode engaged. Closed {n_killed}, minimized {n_min}.")
    parts = []
    if n_killed:
        parts.append(f"Closed {n_killed} app(s): {', '.join(sorted(set(killed)))}")
    if n_min:
        parts.append(f"Minimized {n_min} distracting window(s).")
    if not parts:
        parts.append("Already in focus — nothing to clear.")
    return " ".join(parts)


def disengage() -> str:
    """Focus 'off' is informational only — we don't auto-reopen apps."""
    return "Focus mode released. Resume as you wish."
