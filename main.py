"""NeoJarvis CLI entry point. Text + voice modes."""
from __future__ import annotations

import argparse
import re
import sys
import traceback

from rich.console import Console
from rich.panel import Panel

from .automation import apps, browser, files, system
from .config import config
from .core import persona, voice
from .core.llm import LLM
from .core.memory import Memory
from .core.router import Router
from .core.scheduler import Scheduler

console = Console()

HELP = """[bold]Slash commands[/bold]
  /voice         switch to voice input
  /text          switch to text input
  /apps          list known apps
  /jobs          list scheduled reminders
  /mute          stop speaking replies
  /unmute        speak replies
  /say <text>    test the TTS (e.g. /say hello there)
  /tts           show which TTS backend is active
  /help          this help
  exit / quit    quit
"""


def _notify(msg: str) -> None:
    console.print(f"\n[yellow]● {msg}[/yellow]")


# Match "<site> in <browser>" pattern, e.g. "youtube in chrome"
_IN_BROWSER_RE = re.compile(
    r"^(?P<site>.+?)\s+in\s+(?P<br>chrome|edge|firefox|brave|browser)\s*$",
    re.IGNORECASE,
)


class NeoJarvis:
    def __init__(self) -> None:
        console.print("[cyan]Booting NeoJarvis...[/cyan]")
        self.llm = LLM()
        try:
            self.memory: Memory | None = Memory()
        except Exception as e:
            console.print(f"[yellow]Memory disabled: {e}[/yellow]")
            self.memory = None
        self.router = Router(llm=self.llm)
        self.scheduler = Scheduler(_notify)
        self.history: list[dict] = []

    def handle(self, text: str) -> tuple[str, bool]:
        intent = self.router.route(text)
        name, arg = intent.name, intent.arg

        if name == "exit":
            return persona.pick(persona.GOODBYE), True

        if name == "open_app":
            return persona.humanize_action(self._handle_open(arg or text)), False

        if name == "browser_task":
            low = (arg or text).lower()
            if low.startswith(("http", "www.")) or "go to" in low or "open url" in low:
                return persona.humanize_action(browser.open_url(arg)), False
            return persona.humanize_action(browser.web_search(arg or text)), False

        if name == "reminder":
            msg = self.scheduler.parse_and_schedule(arg or text)
            if msg:
                return f"{persona.pick(persona.REMINDER_OK)} ({msg})", False
            return "Hmm, I couldn't figure out the time. Try 'in 10 minutes' or 'at 8 pm'.", False

        if name == "memory_save":
            if not self.memory:
                return "Memory's offline — drop the BGE-M3 model in models/bge-m3 and I'll remember things.", False
            self.memory.save(arg, kind="user_note")
            return persona.pick(persona.NOTED), False

        if name == "recall":
            if not self.memory:
                return "Memory's offline right now.", False
            hits = self.memory.search(arg or text, limit=5)
            if not hits:
                return persona.pick(persona.NOTHING_FOUND), False
            return "Here's what I have:\n- " + "\n- ".join(hits), False

        if name == "file_task":
            return (files.open_path(arg) if arg else "Which path?"), False

        if name == "system_task":
            low = (arg or text).lower()
            if "lock" in low:
                return system.lock(), False
            if "shutdown" in low:
                return system.shutdown(confirm="confirm" in low), False
            if "restart" in low:
                return system.restart(confirm="confirm" in low), False
            return system.status(), False

        # chat fallback — enrich with memory
        ctx: list[str] = []
        if self.memory:
            try:
                ctx = self.memory.search(text, limit=3)
            except Exception:
                ctx = []
        reply = self.llm.chat(text, memory_context=ctx, history=self.history)
        self.history.append({"role": "user", "content": text})
        self.history.append({"role": "assistant", "content": reply})
        return reply, False

    def _handle_open(self, arg: str) -> str:
        """Smart open: handles 'X in browser', known sites, then apps."""
        arg = arg.strip().rstrip(".!?,")
        if not arg:
            return "Open what?"

        # "youtube in chrome" → open URL in browser
        m = _IN_BROWSER_RE.match(arg)
        if m:
            site = m.group("site").strip()
            url = browser.resolve_site(site)
            if url:
                return browser.open_url(url)
            return browser.web_search(site)

        # Bare site name like "youtube"
        url = browser.resolve_site(arg)
        if url:
            return browser.open_url(url)

        # App
        return apps.open_app(arg)

    def shutdown(self) -> None:
        self.scheduler.shutdown()


def _voice_capture() -> str | None:
    console.print("[dim]🎤 listening... (Ctrl+C to switch to text)[/dim]")
    try:
        wav = voice.record_until_silence()
    except KeyboardInterrupt:
        raise
    except Exception as e:
        console.print(f"[red]Mic error:[/red] {e}")
        return None
    if wav is None:
        console.print("[dim](no speech detected)[/dim]")
        return None
    with console.status("[dim]✏️  transcribing...[/dim]"):
        try:
            text = voice.stt_whisper(wav)
        except Exception as e:
            console.print(f"[red]STT error:[/red] {e}")
            return None
    return text or None


def main() -> int:
    parser = argparse.ArgumentParser(prog="neojarvis")
    parser.add_argument("--voice", action="store_true", help="start in voice mode")
    parser.add_argument("--mute", action="store_true", help="don't speak replies")
    args = parser.parse_args()

    try:
        neo = NeoJarvis()
    except Exception as e:
        console.print(f"[red]Startup failed:[/red] {e}")
        traceback.print_exc()
        return 1

    mode = "voice" if args.voice else "text"
    speaking = not args.mute

    console.print(
        Panel.fit(
            f"[bold cyan]NeoJarvis[/bold cyan] ready ({mode} mode). "
            f"Type [cyan]/help[/cyan] or 'exit'.\n"
            f"[dim]{voice.tts_status()}[/dim]",
            border_style="cyan",
        )
    )

    try:
        while True:
            # ---- Input ----
            try:
                if mode == "voice":
                    text = _voice_capture()
                    if not text:
                        continue
                    console.print(f"[bold green]you 🎤 >[/bold green] {text}")
                else:
                    text = console.input("[bold green]you >[/bold green] ").strip()
            except (EOFError, KeyboardInterrupt):
                if mode == "voice":
                    console.print("\n[dim]switched to text[/dim]")
                    mode = "text"
                    continue
                console.print()
                break

            if not text:
                continue

            # ---- Slash commands ----
            cmd = text[1:].strip() if text.startswith("/") else None
            if cmd is not None:
                cmd_l = cmd.lower()
                if cmd_l.startswith("say "):
                    msg = cmd[4:].strip() or "Hello, this is Neo."
                    ok = voice.speak(msg)
                    if ok:
                        console.print(f"[dim]spoke: {msg}[/dim]")
                    else:
                        console.print(f"[red]TTS failed.[/red] {voice.tts_status()}")
                    continue
                if cmd_l in ("tts", "audio"):
                    console.print(voice.tts_status())
                    continue
                if cmd_l in ("voice", "v"):
                    mode = "voice"
                    console.print("[dim]→ voice mode[/dim]")
                    continue
                if cmd_l in ("text", "t"):
                    mode = "text"
                    console.print("[dim]→ text mode[/dim]")
                    continue
                if cmd_l == "help":
                    console.print(HELP)
                    continue
                if cmd_l == "apps":
                    console.print("Known apps: " + ", ".join(apps.known_apps()))
                    continue
                if cmd_l == "jobs":
                    jobs = neo.scheduler.list_jobs()
                    console.print("\n".join(jobs) if jobs else "No scheduled jobs.")
                    continue
                if cmd_l == "mute":
                    speaking = False
                    console.print("[dim]muted[/dim]")
                    continue
                if cmd_l == "unmute":
                    speaking = True
                    console.print("[dim]unmuted[/dim]")
                    continue
                console.print(f"[yellow]Unknown command: /{cmd}[/yellow]")
                continue

            # ---- Handle ----
            try:
                with console.status("[dim]🧠 thinking...[/dim]"):
                    reply, done = neo.handle(text)
            except Exception as e:
                console.print(f"[red]Error:[/red] {e}")
                traceback.print_exc()
                continue

            console.print(f"[bold magenta]neo >[/bold magenta] {reply}")
            if speaking:
                try:
                    if not voice.speak(reply):
                        console.print(f"[yellow]TTS silent — {voice.tts_status()}[/yellow]")
                except Exception as e:
                    console.print(f"[red]TTS error:[/red] {e}")
            if done:
                break
    finally:
        neo.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
