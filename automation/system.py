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


def sleep_pc() -> str:
    """Suspend the system."""
    if sys.platform.startswith("win"):
        subprocess.Popen(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"])
        return "Putting PC to sleep."
    if sys.platform == "darwin":
        subprocess.Popen(["pmset", "sleepnow"])
        return "Sleeping."
    subprocess.Popen(["systemctl", "suspend"])
    return "Suspending."


def hibernate() -> str:
    """Hibernate the system."""
    if sys.platform.startswith("win"):
        subprocess.Popen(["shutdown", "/h"])
        return "Hibernating."
    return "Hibernate isn't supported on this OS."


def set_brightness(level: int) -> str:
    """Set screen brightness 0-100. Windows-only via WMI through PowerShell."""
    pct = max(0, min(int(level), 100))
    if sys.platform.startswith("win"):
        ps = (
            "$m=(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods); "
            f"$m.WmiSetBrightness(1,{pct})"
        )
        try:
            subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps],
                check=True, capture_output=True, timeout=5,
            )
            return f"Brightness set to {pct}%."
        except Exception as e:
            return f"Brightness control failed: {e}"
    return "Brightness control isn't wired for this OS."


def empty_recycle_bin() -> str:
    """Empty the Windows recycle bin."""
    if not sys.platform.startswith("win"):
        return "Not on Windows."
    ps = "Clear-RecycleBin -Force -ErrorAction SilentlyContinue"
    try:
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps],
            check=True, capture_output=True, timeout=15,
        )
        return "Recycle bin emptied."
    except Exception as e:
        return f"Failed: {e}"
