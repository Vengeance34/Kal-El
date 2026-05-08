"""Tool-calling agent. Plans and executes multi-step requests via Groq.

Uses OpenAI-compatible function calling. The LLM picks tools, we execute,
feed back results, and loop until it has nothing left to call.
"""
from __future__ import annotations

import json
import re
import time
from typing import Any, Callable

# Recovers the Llama "old-style" function-tag format that some Groq responses
# emit instead of proper OpenAI tool_calls, e.g.
#   <function=open_url {"site_or_url": "youtube"}></function>
_FUNC_TAG_RE = re.compile(
    r"<function=(?P<name>[A-Za-z_][A-Za-z0-9_]*)"
    r"(?:\s+(?P<args>\{.*?\}))?\s*>\s*</function>",
    re.DOTALL,
)

from ..automation import (
    apps,
    briefing as briefing_mod,
    browser,
    extras,
    files,
    focus as focus_mod,
    media,
    notes,
    processes,
    vision,
)
from ..automation import keyboard as kbd
from ..automation import system as sys_mod
from ..automation import windows as win_mod
from ..config import config
from . import aliases, missionlog, persona, personas, profile as profile_mod, voice as voice_mod

AGENT_SYSTEM = """You are NeoJarvis, a friendly, capable AI assistant living on the user's PC.
You can call tools to actually do things on the system. Be concise and warm — talk like a sharp friend.

Guidelines:
- Multi-step requests: break them down. e.g. "open notepad and write hello" → open_app('notepad'), wait_seconds(1.0), type_text('hello').
- After opening a desktop app to type into it, ALWAYS call wait_seconds(1.0) before type_text.
- "search X on youtube" / "youtube X" → search_in('youtube', 'X'), don't open the app.
- "open <site>" where site is a website (youtube, gmail, github) → open_url, not open_app.
- "open <app>" for desktop apps (notepad, chrome, vscode) → open_app.
- "what's on my screen" / "look at this" / "describe my screen" → vision_describe.
- "play / pause / next song / previous track" → media tool.
- "minimize / maximize / close window" → window tool.
- "translate X to Y" → translate tool.
- "what's trending" / "tech news" → news tool.
- For chitchat, questions, explanations: don't call tools. Just reply directly.
- After calling tools, finish with a short, natural one-line confirmation in the assistant message.
- Never invent results. If a tool returns an error, tell the user honestly.
"""


# ---- Tool registry ------------------------------------------------------
ToolFn = Callable[..., str]


def _build_tools(neo) -> tuple[list[dict], dict[str, ToolFn]]:
    """Return (OpenAI-style tool schemas, name→callable map). `neo` is the host
    object exposing memory + scheduler."""

    def open_app_t(name: str) -> str:
        return persona.humanize_action(apps.open_app(name))

    def open_url_t(site_or_url: str) -> str:
        return persona.humanize_action(browser.open_url(site_or_url))

    def search_web_t(query: str) -> str:
        return persona.humanize_action(browser.web_search(query))

    def search_in_t(site: str, query: str) -> str:
        return persona.humanize_action(browser.search_in(site, query))

    def type_text_t(text: str) -> str:
        return kbd.type_text(text)

    def press_key_t(key: str, presses: int = 1) -> str:
        return kbd.press_key(key, presses=presses)

    def hotkey_t(keys: str) -> str:
        # accept "ctrl+a" or comma form
        parts = [k.strip() for k in keys.replace(",", "+").split("+") if k.strip()]
        return kbd.hotkey(*parts)

    def wait_seconds_t(seconds: float) -> str:
        return kbd.wait(seconds)

    def set_reminder_t(when: str, message: str) -> str:
        text = f"remind me {when} to {message}".strip()
        msg = neo.scheduler.parse_and_schedule(text)
        return msg or "Couldn't parse the reminder time."

    def save_memory_t(text: str) -> str:
        if not neo.memory:
            return "Memory is offline."
        neo.memory.save(text, kind="user_note")
        return persona.pick(persona.NOTED)

    def recall_memory_t(query: str) -> str:
        if not neo.memory:
            return "Memory is offline."
        hits = neo.memory.search(query, limit=5)
        if not hits:
            return persona.pick(persona.NOTHING_FOUND)
        return "Here's what I have:\n- " + "\n- ".join(hits)

    def system_status_t() -> str:
        return sys_mod.status()

    def lock_screen_t() -> str:
        return sys_mod.lock()

    def open_path_t(path: str) -> str:
        return files.open_path(path)

    def find_files_t(root: str, pattern: str) -> str:
        results = files.find_files(root, pattern, limit=15)
        return "\n".join(results) if results else "No matches."

    def now_t() -> str:
        return extras.now()

    def weather_t(city: str = "") -> str:
        return extras.weather(city)

    def wiki_t(topic: str) -> str:
        return extras.wiki(topic)

    def clipboard_get_t() -> str:
        return extras.clipboard_get()

    def clipboard_set_t(text: str) -> str:
        return extras.clipboard_set(text)

    def screenshot_t() -> str:
        return extras.screenshot()

    def volume_t(action: str, steps: int = 3) -> str:
        return extras.volume(action, steps)

    def calculate_t(expression: str) -> str:
        return extras.calculate(expression)

    def vision_describe_t(prompt: str = "") -> str:
        return vision.describe_screen(prompt)

    def media_t(action: str) -> str:
        return media.media(action)

    def window_t(action: str) -> str:
        return win_mod.window(action)

    def list_windows_t() -> str:
        return win_mod.list_windows()

    def focus_window_t(title_substring: str) -> str:
        return win_mod.focus_window(title_substring)

    def list_processes_t(filter_name: str = "", limit: int = 25) -> str:
        return processes.list_processes(filter_name, limit)

    def kill_process_t(name_or_pid: str) -> str:
        return processes.kill_process(name_or_pid)

    def translate_t(text: str, target_language: str = "English") -> str:
        return extras.translate(text, target_language)

    def news_t(topic: str = "", limit: int = 8) -> str:
        return extras.news(topic, limit)

    def summarize_url_t(url: str, focus: str = "") -> str:
        return extras.summarize_url(url, focus)

    def stock_price_t(symbol: str) -> str:
        return extras.stock_price(symbol)

    def crypto_price_t(coin: str, vs: str = "usd") -> str:
        return extras.crypto_price(coin, vs)

    def convert_currency_t(amount: float, from_cur: str, to_cur: str) -> str:
        return extras.convert_currency(amount, from_cur, to_cur)

    def convert_unit_t(amount: float, from_unit: str, to_unit: str) -> str:
        return extras.convert_unit(amount, from_unit, to_unit)

    def define_word_t(word: str) -> str:
        return extras.define_word(word)

    def generate_password_t(length: int = 16, symbols: bool = True) -> str:
        return extras.generate_password(length, symbols)

    def compose_email_t(to: str, subject: str = "", body: str = "") -> str:
        return extras.compose_email(to, subject, body)

    def pdf_read_t(path: str) -> str:
        return extras.pdf_read(path)

    def pdf_ask_t(path: str, question: str) -> str:
        return extras.pdf_ask(path, question)

    def ip_info_t() -> str:
        return extras.ip_info()

    def add_note_t(text: str) -> str:
        return notes.add_note(text)

    def list_notes_t(only_open: bool = False, limit: int = 20) -> str:
        return notes.list_notes(only_open, limit)

    def mark_note_done_t(index: int) -> str:
        return notes.mark_done(index)

    def delete_note_t(index: int) -> str:
        return notes.delete_note(index)

    def clear_notes_t(only_done: bool = False) -> str:
        return notes.clear_notes(only_done)

    def sleep_pc_t() -> str:
        return sys_mod.sleep_pc()

    def hibernate_t() -> str:
        return sys_mod.hibernate()

    def set_brightness_t(level: int) -> str:
        return sys_mod.set_brightness(level)

    def empty_recycle_bin_t() -> str:
        return sys_mod.empty_recycle_bin()

    def briefing_t() -> str:
        return briefing_mod.briefing(neo.scheduler)

    def diagnostics_t() -> str:
        return extras.diagnostics()

    def focus_mode_t(action: str = "on") -> str:
        a = (action or "on").lower().strip()
        if a in ("off", "release", "stop", "end"):
            return focus_mod.disengage()
        return focus_mod.engage()

    def mission_log_t(limit: int = 15, tool_name: str = "") -> str:
        return missionlog.recent(limit, tool_name)

    def set_persona_t(name: str) -> str:
        key = (name or "").strip().lower()
        if key not in personas.list_keys():
            return (
                f"Unknown persona '{name}'. Available: "
                + ", ".join(personas.list_keys())
            )
        prof = profile_mod.update(persona=key)
        # auto-apply persona's voice hint unless user set their own
        if not prof.get("voice"):
            voice_mod.set_voice(personas.get(key).voice_hint)
        return f"Persona switched to {personas.get(key).display_name}."

    def get_persona_t() -> str:
        prof = profile_mod.load()
        p = personas.get(prof.get("persona", "default"))
        return f"Current persona: {p.display_name} (key: {p.key})"

    def set_profile_t(
        name: str = "",
        address: str = "",
        city: str = "",
        voice: str = "",
    ) -> str:
        fields = {k: v for k, v in {
            "name": name, "address": address, "city": city, "voice": voice
        }.items() if v}
        if not fields:
            return "Nothing to update. Provide name / address / city / voice."
        prof = profile_mod.update(**fields)
        if voice:
            voice_mod.set_voice(voice)
        return "Profile updated: " + ", ".join(f"{k}={v}" for k, v in fields.items())

    def get_profile_t() -> str:
        prof = profile_mod.load()
        return "\n".join(f"{k}: {v or '(unset)'}" for k, v in prof.items())

    def set_voice_t(name_substring: str) -> str:
        return voice_mod.set_voice(name_substring)

    def list_voices_t() -> str:
        return voice_mod.list_voices()

    def run_alias_t(name: str) -> str:
        steps = aliases.get(name)
        if not steps:
            return f"No alias named '{name}'."
        # Run each step through the agent recursively (as a sub-prompt).
        results = []
        for step in steps:
            try:
                # Use a one-shot run via the parent agent. We append a marker so
                # the LLM knows it's executing a chained step.
                results.append(f"[{step}] → " + neo.agent.run(f"(alias step) {step}"))
            except Exception as e:
                results.append(f"[{step}] failed: {e}")
        return "Alias '{}' done.\n{}".format(name, "\n".join(results))

    callables: dict[str, ToolFn] = {
        "open_app": open_app_t,
        "open_url": open_url_t,
        "search_web": search_web_t,
        "search_in": search_in_t,
        "type_text": type_text_t,
        "press_key": press_key_t,
        "hotkey": hotkey_t,
        "wait_seconds": wait_seconds_t,
        "set_reminder": set_reminder_t,
        "save_memory": save_memory_t,
        "recall_memory": recall_memory_t,
        "system_status": system_status_t,
        "lock_screen": lock_screen_t,
        "open_path": open_path_t,
        "find_files": find_files_t,
        "now": now_t,
        "weather": weather_t,
        "wiki": wiki_t,
        "clipboard_get": clipboard_get_t,
        "clipboard_set": clipboard_set_t,
        "screenshot": screenshot_t,
        "volume": volume_t,
        "calculate": calculate_t,
        "vision_describe": vision_describe_t,
        "media": media_t,
        "window": window_t,
        "list_windows": list_windows_t,
        "focus_window": focus_window_t,
        "list_processes": list_processes_t,
        "kill_process": kill_process_t,
        "translate": translate_t,
        "news": news_t,
        "run_alias": run_alias_t,
        "summarize_url": summarize_url_t,
        "stock_price": stock_price_t,
        "crypto_price": crypto_price_t,
        "convert_currency": convert_currency_t,
        "convert_unit": convert_unit_t,
        "define_word": define_word_t,
        "generate_password": generate_password_t,
        "compose_email": compose_email_t,
        "pdf_read": pdf_read_t,
        "pdf_ask": pdf_ask_t,
        "ip_info": ip_info_t,
        "add_note": add_note_t,
        "list_notes": list_notes_t,
        "mark_note_done": mark_note_done_t,
        "delete_note": delete_note_t,
        "clear_notes": clear_notes_t,
        "sleep_pc": sleep_pc_t,
        "hibernate": hibernate_t,
        "set_brightness": set_brightness_t,
        "empty_recycle_bin": empty_recycle_bin_t,
        "briefing": briefing_t,
        "diagnostics": diagnostics_t,
        "focus_mode": focus_mode_t,
        "mission_log": mission_log_t,
        "set_persona": set_persona_t,
        "get_persona": get_persona_t,
        "set_profile": set_profile_t,
        "get_profile": get_profile_t,
        "set_voice": set_voice_t,
        "list_voices": list_voices_t,
    }

    schemas: list[dict] = [
        _tool("open_app", "Launch a desktop app by common name (chrome, notepad, vscode, spotify, ...)",
              {"name": _str("App name, e.g. 'notepad'.")}, ["name"]),
        _tool("open_url", "Open a URL or known site name in default browser (youtube, gmail, github, or https://...).",
              {"site_or_url": _str("Site name or URL.")}, ["site_or_url"]),
        _tool("search_web", "Google search for a query.",
              {"query": _str("What to search.")}, ["query"]),
        _tool("search_in", "Search a specific site (youtube, github, amazon, wikipedia, twitter, reddit, ...).",
              {"site": _str("Site name."), "query": _str("Search query.")}, ["site", "query"]),
        _tool("type_text", "Type text into the currently focused window. Use after opening an app like notepad.",
              {"text": _str("Text to type.")}, ["text"]),
        _tool("press_key", "Press a single key (enter, tab, esc, down, f5, backspace, ...).",
              {"key": _str("Key name."),
               "presses": {"type": "integer", "description": "How many times.", "default": 1}}, ["key"]),
        _tool("hotkey", "Press a key combination, e.g. 'ctrl+a' or 'ctrl+shift+t'.",
              {"keys": _str("Combo like 'ctrl+a'.")}, ["keys"]),
        _tool("wait_seconds", "Pause execution for N seconds (useful between launching an app and typing into it).",
              {"seconds": {"type": "number", "description": "Seconds, max 30."}}, ["seconds"]),
        _tool("set_reminder", "Schedule a reminder.",
              {"when": _str("Time phrase like 'in 10 minutes' or 'at 8 pm'."),
               "message": _str("What to remind.")}, ["when", "message"]),
        _tool("save_memory", "Save a fact/preference to long-term memory.",
              {"text": _str("Fact to remember.")}, ["text"]),
        _tool("recall_memory", "Search long-term memory.",
              {"query": _str("What to look up.")}, ["query"]),
        _tool("system_status", "Get CPU, RAM, and battery status.", {}, []),
        _tool("lock_screen", "Lock the workstation.", {}, []),
        _tool("open_path", "Open a file or folder path in the OS file explorer.",
              {"path": _str("Path to open.")}, ["path"]),
        _tool("find_files", "Find files matching a glob pattern under a root folder.",
              {"root": _str("Root directory."), "pattern": _str("Glob, e.g. '*.pdf'.")}, ["root", "pattern"]),
        _tool("now", "Get the current date and time.", {}, []),
        _tool("weather", "Get the current weather for a city (omit for auto-detect).",
              {"city": _str("City name, optional.")}, []),
        _tool("wiki", "Get a Wikipedia summary for a topic.",
              {"topic": _str("Topic.")}, ["topic"]),
        _tool("clipboard_get", "Read current clipboard text.", {}, []),
        _tool("clipboard_set", "Set clipboard text.",
              {"text": _str("Text to copy.")}, ["text"]),
        _tool("screenshot", "Take a screenshot, save to ~/Pictures/NeoJarvis.", {}, []),
        _tool("volume", "Adjust system volume.",
              {"action": {"type": "string", "enum": ["up", "down", "mute"]},
               "steps": {"type": "integer", "default": 3}}, ["action"]),
        _tool("calculate", "Evaluate a basic arithmetic expression.",
              {"expression": _str("e.g. '2 + 2 * 3'.")}, ["expression"]),
        _tool("vision_describe",
              "Take a screenshot and have a vision model describe it. Use when the "
              "user asks 'what's on my screen', 'describe this', 'look at my screen', "
              "or wants to summarize visible content.",
              {"prompt": _str("Optional question or instruction about the screen.")},
              []),
        _tool("media",
              "Send a media key to control the system audio playback.",
              {"action": {"type": "string", "enum": ["play", "pause", "next", "previous", "stop"]}},
              ["action"]),
        _tool("window",
              "Manage the active window via OS shortcuts.",
              {"action": {"type": "string",
                          "enum": ["minimize", "maximize", "restore", "close",
                                    "next_window", "prev_window", "show_desktop",
                                    "snap_left", "snap_right", "task_view",
                                    "switch_desktop_left", "switch_desktop_right",
                                    "new_desktop", "fullscreen"]}},
              ["action"]),
        _tool("list_windows", "List visible window titles.", {}, []),
        _tool("focus_window",
              "Bring a window to the front by matching its title.",
              {"title_substring": _str("Substring of the window title.")},
              ["title_substring"]),
        _tool("list_processes",
              "List running processes, optionally filtered by name substring, "
              "sorted by CPU usage.",
              {"filter_name": _str("Optional name substring."),
               "limit": {"type": "integer", "default": 25}},
              []),
        _tool("kill_process",
              "Terminate processes by name (substring match) or by PID.",
              {"name_or_pid": _str("Process name or PID.")},
              ["name_or_pid"]),
        _tool("translate",
              "Translate text into a target language.",
              {"text": _str("Text to translate."),
               "target_language": _str("Target language (e.g. 'Spanish', 'Hindi').")},
              ["text"]),
        _tool("news",
              "Fetch top tech news headlines (Hacker News).",
              {"topic": _str("Optional topic filter."),
               "limit": {"type": "integer", "default": 8}},
              []),
        _tool("run_alias",
              "Execute a saved user alias (a chained sequence of steps the user "
              "previously defined). Use when the user names a known alias.",
              {"name": _str("Alias name.")},
              ["name"]),
        _tool("summarize_url",
              "Fetch a webpage and summarize it.",
              {"url": _str("URL to fetch."),
               "focus": _str("Optional focus, e.g. 'pricing only'.")},
              ["url"]),
        _tool("stock_price",
              "Get current stock price by ticker (e.g. AAPL, TSLA, MSFT).",
              {"symbol": _str("Ticker symbol.")},
              ["symbol"]),
        _tool("crypto_price",
              "Get current crypto price (e.g. bitcoin, eth, sol).",
              {"coin": _str("Coin name or symbol."),
               "vs": _str("Quote currency (default 'usd').")},
              ["coin"]),
        _tool("convert_currency",
              "Convert money between currencies.",
              {"amount": {"type": "number", "description": "Amount."},
               "from_cur": _str("Source currency code (USD, EUR, INR, ...)."),
               "to_cur": _str("Target currency code.")},
              ["amount", "from_cur", "to_cur"]),
        _tool("convert_unit",
              "Convert between common units (km/mi, kg/lb, c/f, etc.).",
              {"amount": {"type": "number", "description": "Amount."},
               "from_unit": _str("Source unit."),
               "to_unit": _str("Target unit.")},
              ["amount", "from_unit", "to_unit"]),
        _tool("define_word",
              "Look up a dictionary definition.",
              {"word": _str("Word to define.")},
              ["word"]),
        _tool("generate_password",
              "Generate a strong random password.",
              {"length": {"type": "integer", "default": 16, "description": "Length 8-64."},
               "symbols": {"type": "boolean", "default": True}},
              []),
        _tool("compose_email",
              "Open the default mail client with a prefilled draft.",
              {"to": _str("Recipient email address."),
               "subject": _str("Subject line."),
               "body": _str("Body text.")},
              ["to"]),
        _tool("pdf_read",
              "Extract text from a local PDF file.",
              {"path": _str("Path to PDF file.")},
              ["path"]),
        _tool("pdf_ask",
              "Read a local PDF and answer a question about it.",
              {"path": _str("Path to PDF."),
               "question": _str("Question to answer.")},
              ["path", "question"]),
        _tool("ip_info",
              "Get the user's public IP, location, and ISP.", {}, []),
        _tool("add_note",
              "Save a quick text note / todo.",
              {"text": _str("Note content.")},
              ["text"]),
        _tool("list_notes",
              "List saved notes.",
              {"only_open": {"type": "boolean", "default": False,
                              "description": "Only show notes not yet done."},
               "limit": {"type": "integer", "default": 20}},
              []),
        _tool("mark_note_done",
              "Mark a note as done by its 1-based index.",
              {"index": {"type": "integer", "description": "Note index from list_notes."}},
              ["index"]),
        _tool("delete_note",
              "Delete a note by its 1-based index.",
              {"index": {"type": "integer"}}, ["index"]),
        _tool("clear_notes",
              "Clear notes. Set only_done=true to keep open ones.",
              {"only_done": {"type": "boolean", "default": False}}, []),
        _tool("sleep_pc",
              "Put the computer to sleep.", {}, []),
        _tool("hibernate",
              "Hibernate the computer.", {}, []),
        _tool("set_brightness",
              "Set screen brightness 0-100 (Windows).",
              {"level": {"type": "integer", "description": "0-100"}}, ["level"]),
        _tool("empty_recycle_bin",
              "Empty the Windows recycle bin.", {}, []),
        _tool("briefing",
              "Generate a Jarvis-style daily briefing: time, weather, system "
              "status, scheduled reminders, open notes, and top news.",
              {}, []),
        _tool("diagnostics",
              "Run a comprehensive system + integrations health check "
              "(CPU, RAM, disk, network, Groq API, Qdrant).",
              {}, []),
        _tool("focus_mode",
              "Engage or disengage focus mode. When on, closes distracting apps "
              "(Spotify, Discord, Telegram, Steam, etc.) and minimizes "
              "distracting browser tabs (YouTube, Twitter, Reddit, etc.).",
              {"action": {"type": "string", "enum": ["on", "off"]}}, []),
        _tool("mission_log",
              "Show recent tool actions the agent has executed.",
              {"limit": {"type": "integer", "default": 15},
               "tool_name": _str("Optional: filter by tool name.")}, []),
        _tool("set_persona",
              "Switch personality. Choices: jarvis, friday, ultron, default.",
              {"name": _str("Persona key.")}, ["name"]),
        _tool("get_persona", "Show current persona.", {}, []),
        _tool("set_profile",
              "Update the user profile. All fields optional — only provided ones change.",
              {"name": _str("Your preferred name."),
               "address": _str("How NeoJarvis should address you (e.g. 'sir', 'boss')."),
               "city": _str("Your city, used by weather/briefing."),
               "voice": _str("SAPI voice substring (e.g. 'David', 'Zira').")},
              []),
        _tool("get_profile", "Show the saved user profile.", {}, []),
        _tool("set_voice",
              "Set the TTS voice (Windows SAPI) by name substring.",
              {"name_substring": _str("Voice name substring.")}, ["name_substring"]),
        _tool("list_voices", "List installed Windows SAPI voices.", {}, []),
    ]
    return schemas, callables


def _tool(name: str, desc: str, props: dict, required: list[str]) -> dict:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": desc,
            "parameters": {
                "type": "object",
                "properties": props,
                "required": required,
            },
        },
    }


def _str(desc: str) -> dict:
    return {"type": "string", "description": desc}


# ---- Agent --------------------------------------------------------------
class Agent:
    def __init__(self, llm, neo) -> None:
        self.llm = llm
        self.neo = neo
        self.tools, self.callables = _build_tools(neo)
        self.history: list[dict] = []

    def run(self, user_input: str, on_tool: Callable[[str, dict, str], None] | None = None) -> str:
        """Run the agent for one user turn. Returns the final assistant text."""
        # Inject memory context
        context_parts: list[str] = []
        if self.neo.memory:
            try:
                hits = self.neo.memory.search(user_input, limit=3)
                if hits:
                    context_parts.append("Relevant memory:\n- " + "\n- ".join(hits))
            except Exception:
                pass

        # Persona + user profile shape the system prompt.
        prof = profile_mod.load()
        persona_obj = personas.get(prof.get("persona", "jarvis"))
        addr = (prof.get("address") or persona_obj.address or "").strip()
        name = (prof.get("name") or "").strip()
        addr_resolved = name or addr or ""
        prof_block = []
        if name:
            prof_block.append(f"User name: {name}")
        if addr_resolved:
            prof_block.append(f"Preferred address: {addr_resolved}")
        if prof.get("city"):
            prof_block.append(f"User location: {prof['city']}")
        prof_text = "\n".join(prof_block)

        sys_prompt = AGENT_SYSTEM + "\n\n" + persona_obj.overlay
        if prof_text:
            sys_prompt += "\n\n" + prof_text

        messages: list[dict] = [{"role": "system", "content": sys_prompt}]
        alias_names = aliases.names()
        if alias_names:
            messages.append(
                {
                    "role": "system",
                    "content": "Known user aliases (call run_alias with the name): "
                    + ", ".join(alias_names),
                }
            )
        if context_parts:
            messages.append({"role": "system", "content": "\n\n".join(context_parts)})
        messages.extend(self.history[-12:])
        messages.append({"role": "user", "content": user_input})

        client = self.llm.client
        model = self.llm.model
        final_text = ""
        recovery_strikes = 0

        for _ in range(10):  # safety cap on tool-call iterations
            try:
                resp = client.chat.completions.create(
                    model=model,
                    messages=messages,
                    tools=self.tools,
                    tool_choice="auto",
                    temperature=0.4,
                    max_tokens=600,
                )
            except Exception as e:
                # Recover from the Llama "<function=name args></function>" glitch.
                recovered = self._try_recover_tool_call(e, messages, on_tool)
                if recovered:
                    recovery_strikes += 1
                    if recovery_strikes >= 3:
                        # Too many malformed calls in a row — bail to plain chat.
                        final_text = self._plain_chat_fallback(messages)
                        break
                    continue
                # Last-ditch: drop tools entirely and just chat.
                final_text = self._plain_chat_fallback(messages)
                break
            msg = resp.choices[0].message
            tool_calls = getattr(msg, "tool_calls", None) or []

            # Some models smuggle the malformed tag into content even on a 200.
            if not tool_calls and msg.content:
                m = _FUNC_TAG_RE.search(msg.content)
                if m:
                    name, args = self._parse_func_tag(m)
                    self._inject_call_and_run(messages, name, args, on_tool)
                    continue

            # Append assistant message (must include tool_calls if any)
            assistant_entry: dict[str, Any] = {"role": "assistant", "content": msg.content or ""}
            if tool_calls:
                assistant_entry["tool_calls"] = [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments or "{}",
                        },
                    }
                    for tc in tool_calls
                ]
            messages.append(assistant_entry)

            if not tool_calls:
                final_text = (msg.content or "").strip()
                break

            # Execute each tool call
            for tc in tool_calls:
                name = tc.function.name
                try:
                    args = json.loads(tc.function.arguments or "{}")
                except json.JSONDecodeError:
                    args = {}
                fn = self.callables.get(name)
                if fn is None:
                    result = f"Unknown tool: {name}"
                else:
                    try:
                        result = fn(**args)
                    except TypeError as e:
                        result = f"Bad arguments for {name}: {e}"
                    except Exception as e:
                        result = f"{name} failed: {e}"
                missionlog.record(name, args, result)
                if on_tool:
                    try:
                        on_tool(name, args, result)
                    except Exception:
                        pass
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "name": name,
                        "content": str(result)[:1500],
                    }
                )
            # small pacing so windows have time to settle (helps after open_app)
            time.sleep(0.05)

        if not final_text:
            final_text = "Done."
        # update conversation memory
        self.history.append({"role": "user", "content": user_input})
        self.history.append({"role": "assistant", "content": final_text})
        return final_text

    # ---- Recovery helpers ------------------------------------------------
    @staticmethod
    def _parse_func_tag(m: re.Match) -> tuple[str, dict]:
        name = m.group("name")
        raw_args = m.group("args") or "{}"
        try:
            args = json.loads(raw_args)
        except json.JSONDecodeError:
            args = {}
        return name, args

    def _try_recover_tool_call(
        self,
        err: Exception,
        messages: list[dict],
        on_tool: Callable[[str, dict, str], None] | None,
    ) -> bool:
        """If the API rejected a malformed tool call, parse it from the error
        body, execute it ourselves, and append a synthetic assistant + tool
        message so the next turn can proceed. Returns True if recovered.
        """
        body = getattr(err, "body", None) or getattr(err, "response", None)
        # body can be a dict, or err.body might be missing — try several places
        info: dict | None = None
        if isinstance(body, dict):
            info = body
        else:
            try:
                # groq error has .response.json() in some versions
                info = body.json() if body is not None else None  # type: ignore[union-attr]
            except Exception:
                info = None
        if info is None:
            # Fall back to parsing the str(err)
            txt = str(err)
            err_obj = {"error": {}}
            if "failed_generation" in txt:
                # crude extract
                idx = txt.find("failed_generation")
                err_obj["error"]["failed_generation"] = txt[idx:]
                err_obj["error"]["code"] = (
                    "tool_use_failed" if "tool_use_failed" in txt else ""
                )
            info = err_obj

        error = (info or {}).get("error") or {}
        code = error.get("code")
        failed_gen = error.get("failed_generation") or ""
        if code != "tool_use_failed" or not failed_gen:
            return False

        m = _FUNC_TAG_RE.search(failed_gen)
        if not m:
            return False

        name, args = self._parse_func_tag(m)
        self._inject_call_and_run(messages, name, args, on_tool)
        return True

    def _inject_call_and_run(
        self,
        messages: list[dict],
        name: str,
        args: dict,
        on_tool: Callable[[str, dict, str], None] | None,
    ) -> None:
        """Synthesize a proper assistant tool_call + execute + append result."""
        fn = self.callables.get(name)
        if fn is None:
            result = f"Unknown tool: {name}"
        else:
            try:
                result = fn(**args)
            except TypeError as e:
                result = f"Bad arguments for {name}: {e}"
            except Exception as e:
                result = f"{name} failed: {e}"

        missionlog.record(name, args, result)
        if on_tool:
            try:
                on_tool(name, args, result)
            except Exception:
                pass

        call_id = f"call_recover_{int(time.time() * 1000)}"
        messages.append(
            {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {
                        "id": call_id,
                        "type": "function",
                        "function": {"name": name, "arguments": json.dumps(args)},
                    }
                ],
            }
        )
        messages.append(
            {
                "role": "tool",
                "tool_call_id": call_id,
                "name": name,
                "content": str(result)[:1500],
            }
        )

    def _plain_chat_fallback(self, messages: list[dict]) -> str:
        """If tool calling is broken, drop tools and ask for a plain answer."""
        try:
            resp = self.llm.client.chat.completions.create(
                model=self.llm.model,
                messages=messages
                + [
                    {
                        "role": "system",
                        "content": "Tool calling is unavailable for this turn — "
                        "answer the user briefly without using any tools.",
                    }
                ],
                temperature=0.4,
                max_tokens=400,
            )
            return (resp.choices[0].message.content or "Done.").strip()
        except Exception as e:
            return f"Sorry, I hit a snag ({e})."
