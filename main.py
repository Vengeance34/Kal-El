"""NeoJarvis CLI entry point. Text + voice modes, agent-driven."""
from __future__ import annotations

import argparse
import sys
import traceback

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel

from .automation import apps
from .config import config
from .core import (
    aliases,
    history as history_store,
    missionlog,
    monitor,
    persona,
    personas,
    profile as profile_mod,
    voice,
)
from .core.agent import Agent
from .core.llm import LLM
from .core.memory import Memory
from .core.scheduler import Scheduler

console = Console()

HELP = """[bold]Slash commands[/bold]
  [cyan]Mode[/cyan]
  /voice         switch to voice input
  /wake          switch to wake-word mode (only responds after wake word)
  /text          switch to text input
  [cyan]Personality[/cyan]
  /persona [name]                show or switch persona (jarvis|friday|ultron|default)
  /profile                       show user profile
  /profile name=Tony address=sir city=Bangalore voice=Zira
  /voices                        list installed system voices
  /setvoice <substring>          pick a system voice (e.g. /setvoice David)
  [cyan]Operations[/cyan]
  /briefing      jarvis-style daily briefing
  /log [N]       show recent tool actions
  /monitor on|off  toggle background system alerts
  /apps          list known apps
  /jobs          list scheduled reminders
  /mute          /unmute     toggle speaking replies
  /say <text>    test the TTS
  /tts           show which TTS backend is active
  /trace on|off  show tool calls as the agent runs
  /md on|off     toggle markdown rendering of replies (default on)
  /clear         clear in-memory conversation history
  /aliases       list saved aliases
  /alias <name> = <step1> | <step2> | ...   define an alias
  /unalias <name>   delete an alias
  /run <name>    run a saved alias
  /help          this help
  exit / quit    quit
"""


def _notify(msg: str) -> None:
    console.print(f"\n[yellow]● {msg}[/yellow]")


class NeoJarvis:
    def __init__(self, persist_history: bool = True, monitor_enabled: bool = True) -> None:
        console.print("[cyan]Booting NeoJarvis...[/cyan]")
        self.llm = LLM()
        try:
            self.memory: Memory | None = Memory()
        except Exception as e:
            console.print(f"[yellow]Memory disabled: {e}[/yellow]")
            self.memory = None
        self.scheduler = Scheduler(_notify)
        self.agent = Agent(self.llm, self)

        # Apply persona voice on boot
        prof = profile_mod.load()
        v_hint = prof.get("voice") or personas.get(prof.get("persona", "default")).voice_hint
        if v_hint:
            voice.set_voice(v_hint)

        # Mission log + persistent history
        missionlog.load()
        self._persist_history = persist_history
        if persist_history:
            loaded = history_store.load()
            if loaded:
                self.agent.history = loaded
                console.print(f"[dim]Loaded {len(loaded)} prior messages.[/dim]")

        # Background monitoring
        if monitor_enabled:
            monitor.start(self.scheduler.sched, _notify, interval_s=90)

    def shutdown(self) -> None:
        missionlog.flush()
        if self._persist_history:
            history_store.save(self.agent.history)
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


def _is_exit(text: str) -> bool:
    return text.strip().lower() in {"exit", "quit", "bye", "goodbye"}


def _print_reply(reply: str, render_markdown: bool) -> None:
    """Print the assistant reply, with optional Markdown rendering."""
    console.print("[bold magenta]neo >[/bold magenta] ", end="")
    if render_markdown and any(c in reply for c in ("**", "`", "#", "- ", "1. ", "* ")):
        console.print(Markdown(reply))
    else:
        console.print(reply)


def main() -> int:
    parser = argparse.ArgumentParser(prog="neojarvis")
    parser.add_argument("--voice", action="store_true", help="start in voice mode")
    parser.add_argument("--wake", action="store_true",
                        help="continuous voice mode that only responds when you say the wake word "
                             "(default 'neo'; configure via WAKE_WORD)")
    parser.add_argument("--mute", action="store_true", help="don't speak replies")
    parser.add_argument("--trace", action="store_true", help="show tool calls")
    parser.add_argument("--no-history", action="store_true",
                        help="don't load/save conversation history to disk")
    parser.add_argument("--no-monitor", action="store_true",
                        help="disable background battery/CPU/RAM/disk alerts")
    parser.add_argument("--no-greet", action="store_true",
                        help="skip the boot-up greeting")
    parser.add_argument("--persona",
                        help="override saved persona for this session "
                             "(jarvis, friday, ultron, default)")
    args = parser.parse_args()

    if args.persona:
        profile_mod.update(persona=args.persona.strip().lower())

    try:
        neo = NeoJarvis(
            persist_history=not args.no_history,
            monitor_enabled=not args.no_monitor,
        )
    except Exception as e:
        console.print(f"[red]Startup failed:[/red] {e}")
        traceback.print_exc()
        return 1

    mode = "wake" if args.wake else ("voice" if args.voice else "text")
    speaking = not args.mute
    trace = args.trace
    render_markdown = True
    wake_word = config.wake_word

    prof = profile_mod.load()
    persona_obj = personas.get(prof.get("persona", "default"))
    console.print(
        Panel.fit(
            f"[bold cyan]{persona_obj.display_name}[/bold cyan] online "
            f"({mode} mode, persona: {persona_obj.key}). "
            f"Type [cyan]/help[/cyan] or 'exit'.\n"
            f"[dim]{voice.tts_status()}[/dim]",
            border_style="cyan",
        )
    )

    # Boot greeting
    if not args.no_greet:
        try:
            greet = personas.greeting(persona_obj, name=prof.get("name", ""))
            _print_reply(greet, render_markdown)
            if speaking:
                voice.speak(greet)
        except Exception:
            pass

    def on_tool(name: str, args_: dict, result: str) -> None:
        if not trace:
            return
        short = (str(result) or "").splitlines()[0][:80]
        console.print(f"[dim]  ↳ {name}({args_}) → {short}[/dim]")

    try:
        while True:
            # ---- Input ----
            try:
                if mode in ("voice", "wake"):
                    text = _voice_capture()
                    if not text:
                        continue
                    if mode == "wake":
                        # Only act on utterances that contain the wake word.
                        # Strip the wake phrase before processing.
                        lowered = text.lower()
                        if wake_word and wake_word in lowered:
                            idx = lowered.find(wake_word) + len(wake_word)
                            stripped = text[idx:].lstrip(" ,.!?")
                            if not stripped:
                                console.print("[dim]🪄 wake heard — listening for your request[/dim]")
                                follow_up = _voice_capture()
                                if not follow_up:
                                    continue
                                text = follow_up
                            else:
                                text = stripped
                            console.print(f"[bold green]you 🎤 >[/bold green] {text}")
                        else:
                            # not addressed to NeoJarvis — stay quiet
                            continue
                    else:
                        console.print(f"[bold green]you 🎤 >[/bold green] {text}")
                else:
                    text = console.input("[bold green]you >[/bold green] ").strip()
            except (EOFError, KeyboardInterrupt):
                if mode in ("voice", "wake"):
                    console.print("\n[dim]switched to text[/dim]")
                    mode = "text"
                    continue
                console.print()
                break

            if not text:
                continue

            # ---- Slash commands ----
            if text.startswith("/"):
                cmd = text[1:].strip()
                cmd_l = cmd.lower()
                if cmd_l.startswith("say "):
                    msg = cmd[4:].strip() or "Hello, this is Neo."
                    ok = voice.speak(msg)
                    console.print(
                        f"[dim]spoke: {msg}[/dim]"
                        if ok
                        else f"[red]TTS failed.[/red] {voice.tts_status()}"
                    )
                    continue
                if cmd_l in ("tts", "audio"):
                    console.print(voice.tts_status())
                    continue
                if cmd_l in ("voice", "v"):
                    mode = "voice"; console.print("[dim]→ voice mode[/dim]"); continue
                if cmd_l in ("wake", "w"):
                    mode = "wake"
                    console.print(f"[dim]→ wake mode (say '{wake_word}' first)[/dim]")
                    continue
                if cmd_l in ("text", "t"):
                    mode = "text"; console.print("[dim]→ text mode[/dim]"); continue
                if cmd_l == "help":
                    console.print(HELP); continue
                if cmd_l == "apps":
                    console.print("Known apps: " + ", ".join(apps.known_apps())); continue
                if cmd_l == "jobs":
                    jobs = neo.scheduler.list_jobs()
                    console.print("\n".join(jobs) if jobs else "No scheduled jobs."); continue
                if cmd_l == "mute":
                    speaking = False; console.print("[dim]muted[/dim]"); continue
                if cmd_l == "unmute":
                    speaking = True; console.print("[dim]unmuted[/dim]"); continue
                if cmd_l.startswith("trace"):
                    parts = cmd_l.split()
                    trace = (len(parts) < 2) or (parts[1] in ("on", "1", "true", "yes"))
                    console.print(f"[dim]trace {'on' if trace else 'off'}[/dim]"); continue
                if cmd_l == "briefing":
                    from .automation.briefing import briefing as _b
                    text_brief = _b(neo.scheduler)
                    _print_reply(text_brief, render_markdown)
                    if speaking:
                        voice.speak(text_brief.replace("---", ""))
                    continue
                if cmd_l == "voices":
                    console.print(voice.list_voices()); continue
                if cmd_l.startswith("setvoice "):
                    name = cmd[len("setvoice "):].strip()
                    if name:
                        profile_mod.update(voice=name)
                    console.print(voice.set_voice(name)); continue
                if cmd_l.startswith("persona"):
                    parts = cmd.split(maxsplit=1)
                    if len(parts) == 1:
                        p = profile_mod.load()
                        cur = personas.get(p.get("persona", "default"))
                        console.print(
                            f"Current: [bold]{cur.display_name}[/bold] (key: {cur.key}). "
                            f"Available: {', '.join(personas.list_keys())}"
                        )
                    else:
                        key = parts[1].strip().lower()
                        if key not in personas.list_keys():
                            console.print(f"[yellow]Unknown persona '{key}'.[/yellow]")
                        else:
                            profile_mod.update(persona=key)
                            new_p = personas.get(key)
                            saved = profile_mod.load()
                            if not saved.get("voice"):
                                voice.set_voice(new_p.voice_hint)
                            console.print(f"[dim]→ persona: {new_p.display_name}[/dim]")
                    continue
                if cmd_l.startswith("profile"):
                    body = cmd[len("profile"):].strip()
                    if not body:
                        prof_d = profile_mod.load()
                        for k, v in prof_d.items():
                            console.print(f"  {k}: {v or '(unset)'}")
                        continue
                    # parse key=value pairs
                    fields: dict[str, str] = {}
                    for tok in body.split():
                        if "=" in tok:
                            k, _, v = tok.partition("=")
                            fields[k.strip()] = v.strip()
                    if not fields:
                        console.print("[yellow]Use: /profile name=Tony address=sir city=NYC[/yellow]")
                        continue
                    prof_d = profile_mod.update(**fields)
                    console.print("[dim]profile updated[/dim]")
                    if "voice" in fields:
                        voice.set_voice(fields["voice"])
                    continue
                if cmd_l.startswith("log"):
                    parts = cmd.split()
                    n = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 15
                    console.print(missionlog.recent(n)); continue
                if cmd_l.startswith("monitor"):
                    parts = cmd_l.split()
                    if len(parts) < 2 or parts[1] in ("on", "1", "true"):
                        monitor.start(neo.scheduler.sched, _notify, interval_s=90)
                        console.print("[dim]monitor on[/dim]")
                    else:
                        monitor.stop(neo.scheduler.sched)
                        console.print("[dim]monitor off[/dim]")
                    continue
                if cmd_l.startswith("md"):
                    parts = cmd_l.split()
                    render_markdown = (len(parts) < 2) or (parts[1] in ("on", "1", "true", "yes"))
                    console.print(f"[dim]markdown {'on' if render_markdown else 'off'}[/dim]"); continue
                if cmd_l == "clear":
                    neo.agent.history.clear()
                    console.print("[dim]history cleared[/dim]"); continue
                if cmd_l == "aliases":
                    console.print(aliases.listing()); continue
                if cmd_l.startswith("alias "):
                    parsed = aliases.parse_definition(cmd[len("alias "):].strip())
                    if not parsed:
                        console.print("[yellow]Use: /alias name = step1 | step2 | step3[/yellow]")
                    else:
                        name, steps = parsed
                        console.print(aliases.add(name, steps))
                    continue
                if cmd_l.startswith("unalias "):
                    console.print(aliases.remove(cmd[len("unalias "):].strip())); continue
                if cmd_l.startswith("run "):
                    name = cmd[len("run "):].strip()
                    steps = aliases.get(name)
                    if not steps:
                        console.print(f"[yellow]No alias '{name}'.[/yellow]")
                        continue
                    console.print(f"[dim]Running alias '{name}' ({len(steps)} steps)[/dim]")
                    for step in steps:
                        console.print(f"[dim]  • {step}[/dim]")
                        try:
                            with console.status("[dim]🧠 thinking...[/dim]"):
                                reply = neo.agent.run(step, on_tool=on_tool)
                            console.print(f"[bold magenta]neo >[/bold magenta] {reply}")
                        except Exception as e:
                            console.print(f"[red]Step failed:[/red] {e}")
                    continue
                console.print(f"[yellow]Unknown command: /{cmd}[/yellow]"); continue

            # ---- Exit shortcut ----
            if _is_exit(text):
                reply = persona.pick(persona.GOODBYE)
                _print_reply(reply, render_markdown)
                if speaking:
                    voice.speak(reply)
                break

            # ---- Agent ----
            try:
                with console.status("[dim]🧠 thinking...[/dim]"):
                    reply = neo.agent.run(text, on_tool=on_tool)
            except Exception as e:
                console.print(f"[red]Error:[/red] {e}")
                traceback.print_exc()
                continue

            _print_reply(reply, render_markdown)
            if speaking:
                try:
                    if not voice.speak(reply):
                        console.print(f"[yellow]TTS silent — {voice.tts_status()}[/yellow]")
                except Exception as e:
                    console.print(f"[red]TTS error:[/red] {e}")
    finally:
        neo.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
