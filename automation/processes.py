"""Process management — list and kill processes by name."""
from __future__ import annotations

import psutil


def list_processes(filter_name: str = "", limit: int = 25) -> str:
    """Return a short list of processes, optionally filtered by name substring,
    sorted by CPU usage."""
    sub = (filter_name or "").lower().strip()
    rows = []
    for p in psutil.process_iter(attrs=["pid", "name", "cpu_percent", "memory_info"]):
        try:
            info = p.info
            name = (info.get("name") or "").lower()
            if sub and sub not in name:
                continue
            mem_mb = (info["memory_info"].rss if info.get("memory_info") else 0) // (1024 * 1024)
            rows.append((info.get("cpu_percent") or 0.0, info.get("pid"), info.get("name") or "?", mem_mb))
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    rows.sort(reverse=True)
    if not rows:
        return f"No matches for '{filter_name}'." if sub else "No processes found."
    lines = [f"{cpu:>5.1f}%  {pid:>6}  {mem:>5}MB  {name}" for cpu, pid, name, mem in rows[:limit]]
    header = f"{'CPU':>6}  {'PID':>6}  {'MEM':>7}  NAME"
    return header + "\n" + "\n".join(lines)


def kill_process(name_or_pid: str) -> str:
    """Terminate processes matching a name (case-insensitive contains) or a PID.
    Returns a summary of how many were terminated."""
    target = (name_or_pid or "").strip()
    if not target:
        return "Need a process name or PID."

    # Numeric → treat as PID
    if target.isdigit():
        try:
            p = psutil.Process(int(target))
            p_name = p.name()
            p.terminate()
            try:
                p.wait(timeout=3)
            except psutil.TimeoutExpired:
                p.kill()
            return f"Killed {p_name} (PID {target})."
        except psutil.NoSuchProcess:
            return f"No process with PID {target}."
        except psutil.AccessDenied:
            return f"Access denied killing PID {target} (try as admin)."

    sub = target.lower()
    killed = []
    failed = []
    for p in psutil.process_iter(attrs=["pid", "name"]):
        try:
            n = (p.info.get("name") or "").lower()
            if sub in n:
                try:
                    p.terminate()
                    killed.append(f"{p.info['name']} ({p.info['pid']})")
                except psutil.AccessDenied:
                    failed.append(f"{p.info['name']} ({p.info['pid']})")
        except psutil.NoSuchProcess:
            continue
    if not killed and not failed:
        return f"No running process matching '{name_or_pid}'."
    parts = []
    if killed:
        parts.append(f"Terminated {len(killed)}: " + ", ".join(killed[:6]))
    if failed:
        parts.append(f"Access denied for {len(failed)}: " + ", ".join(failed[:6]))
    return " | ".join(parts)
