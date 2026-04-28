"""System information and safe system actions."""
from __future__ import annotations

import subprocess
import sys

import psutil


def status() -> str:
    cpu = psutil.cpu_percent(interval=0.2)
    vm = psutil.virtual_memory()
    battery = psutil.sensors_battery()
    batt = (
        f"{int(battery.percent)}% {'plugged' if battery.power_plugged else 'on battery'}"
        if battery
        else "n/a"
    )
    return (
        f"CPU {cpu:.0f}% | RAM {vm.percent:.0f}% ({vm.used // (1024**2)}MB / "
        f"{vm.total // (1024**2)}MB) | Battery {batt}"
    )


def lock() -> str:
    if sys.platform.startswith("win"):
        subprocess.Popen(["rundll32.exe", "user32.dll,LockWorkStation"])
        return "Locking workstation."
    return "Lock not supported on this OS here."


def shutdown(confirm: bool = False) -> str:
    if not confirm:
        return "Refusing to shutdown without explicit confirmation."
    if sys.platform.startswith("win"):
        subprocess.Popen(["shutdown", "/s", "/t", "5"])
    else:
        subprocess.Popen(["shutdown", "-h", "now"])
    return "Shutdown scheduled."


def restart(confirm: bool = False) -> str:
    if not confirm:
        return "Refusing to restart without explicit confirmation."
    if sys.platform.startswith("win"):
        subprocess.Popen(["shutdown", "/r", "/t", "5"])
    else:
        subprocess.Popen(["shutdown", "-r", "now"])
    return "Restart scheduled."
