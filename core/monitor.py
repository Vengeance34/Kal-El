"""Background system monitor — periodic checks with cool-down alerts.

Hooks into the existing APScheduler. Emits alerts via a notify(text) callback.
Each alert kind has its own cool-down so you don't get spammed.
"""
from __future__ import annotations

import time
from typing import Callable

import psutil

_state: dict[str, float] = {}  # alert key -> last sent epoch
_active = False


def _maybe(key: str, cooldown_s: float) -> bool:
    now = time.time()
    last = _state.get(key, 0)
    if now - last < cooldown_s:
        return False
    _state[key] = now
    return True


def _check(notify: Callable[[str], None]) -> None:
    try:
        # Battery low + on battery
        b = psutil.sensors_battery()
        if b and not b.power_plugged and b.percent <= 20 and _maybe("batt_low", 600):
            notify(f"Battery is at {int(b.percent)}%. Consider plugging in.")

        # CPU sustained high (sample twice)
        c1 = psutil.cpu_percent(interval=0.5)
        c2 = psutil.cpu_percent(interval=0.5)
        if c1 > 92 and c2 > 92 and _maybe("cpu_hot", 300):
            notify(f"CPU running hot — {c1:.0f}% / {c2:.0f}%. Something is busy.")

        # RAM critical
        vm = psutil.virtual_memory()
        if vm.percent > 92 and _maybe("ram_full", 600):
            notify(f"Memory at {vm.percent:.0f}%. You may want to close a few apps.")

        # Disk space (system drive)
        try:
            d = psutil.disk_usage("C:\\" if hasattr(psutil, "disk_usage") else "/")
            if d.percent > 92 and _maybe("disk_full", 3600):
                notify(f"Primary drive {d.percent:.0f}% full.")
        except Exception:
            pass
    except Exception:
        pass


def start(scheduler, notify: Callable[[str], None], interval_s: int = 90) -> None:
    """Attach periodic checks to the running APScheduler."""
    global _active
    if _active:
        return
    scheduler.add_job(
        _check, "interval", seconds=interval_s, args=[notify], id="neojarvis_monitor"
    )
    _active = True


def stop(scheduler) -> None:
    global _active
    try:
        scheduler.remove_job("neojarvis_monitor")
    except Exception:
        pass
    _active = False


def is_on() -> bool:
    return _active
