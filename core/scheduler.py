"""APScheduler-backed reminders and recurring tasks."""
from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Callable

from apscheduler.schedulers.background import BackgroundScheduler


class Scheduler:
    def __init__(self, notify: Callable[[str], None]) -> None:
        self.sched = BackgroundScheduler()
        self.notify = notify
        self.sched.start()

    def shutdown(self) -> None:
        self.sched.shutdown(wait=False)

    def schedule_reminder(self, message: str, when: datetime) -> str:
        job = self.sched.add_job(
            self.notify, "date", run_date=when, args=[f"[Reminder] {message}"]
        )
        return job.id

    def schedule_in(self, message: str, seconds: int) -> str:
        return self.schedule_reminder(message, datetime.now() + timedelta(seconds=seconds))

    def parse_and_schedule(self, text: str) -> str | None:
        """Parse common forms: 'in 10 minutes X', 'at 8pm X', 'tomorrow X'."""
        text = text.strip().strip(",.")
        # in N (seconds|minutes|hours)
        m = re.search(r"in\s+(\d+)\s*(sec(?:ond)?s?|min(?:ute)?s?|hour?s?|hrs?)\s+(?:to\s+)?(.*)", text, re.I)
        if m:
            n, unit, msg = int(m.group(1)), m.group(2).lower(), m.group(3).strip()
            seconds = n * (1 if unit.startswith("sec") else 60 if unit.startswith("min") else 3600)
            self.schedule_in(msg or "reminder", seconds)
            return f"Reminder set in {n} {unit}."
        # at HH(:MM)? (am|pm)?
        m = re.search(r"at\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\s+(?:to\s+)?(.*)", text, re.I)
        if m:
            hour = int(m.group(1))
            minute = int(m.group(2) or 0)
            ampm = (m.group(3) or "").lower()
            msg = m.group(4).strip()
            if ampm == "pm" and hour < 12:
                hour += 12
            if ampm == "am" and hour == 12:
                hour = 0
            now = datetime.now()
            when = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if when <= now:
                when += timedelta(days=1)
            self.schedule_reminder(msg or "reminder", when)
            return f"Reminder set for {when.strftime('%H:%M')}."
        return None

    def list_jobs(self) -> list[str]:
        return [f"{j.id}: {j.next_run_time} {j.args}" for j in self.sched.get_jobs()]
