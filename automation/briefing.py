"""Daily briefing — aggregates time, weather, news, system status, notes, jobs.

Returns a single 'Jarvis-style' rundown ready to read aloud.
"""
from __future__ import annotations

from . import extras, notes, system as sys_mod
from ..core import profile as profile_mod


def briefing(scheduler=None, max_news: int = 3) -> str:
    p = profile_mod.load()
    name = p.get("name") or p.get("address") or ""
    city = p.get("city", "")

    parts: list[str] = []

    # Header
    parts.append("--- Briefing ---")
    parts.append(f"Time: {extras.now()}")

    # Weather
    if city:
        parts.append(f"Weather: {extras.weather(city)}")

    # System
    parts.append(f"System: {sys_mod.status()}")

    # Pending reminders
    if scheduler is not None:
        try:
            jobs = scheduler.list_jobs()
            if jobs:
                parts.append("Reminders:")
                for j in jobs[:5]:
                    parts.append(f"  • {j}")
        except Exception:
            pass

    # Open notes
    try:
        open_notes = notes.list_notes(only_open=True, limit=5)
        if open_notes and not open_notes.startswith("No notes"):
            parts.append("Open notes:")
            for line in open_notes.splitlines()[:5]:
                parts.append(f"  {line}")
    except Exception:
        pass

    # Top news
    try:
        n = extras.news("", limit=max_news)
        if n and not n.startswith("News fetch"):
            parts.append("Top stories:")
            for line in n.splitlines():
                parts.append(f"  {line}")
    except Exception:
        pass

    parts.append("--- End briefing ---")
    return "\n".join(parts)
