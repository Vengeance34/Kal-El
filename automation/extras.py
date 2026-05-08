"""Extra helpers — time, weather, wiki, clipboard, screenshot, volume, math."""
from __future__ import annotations

import datetime as _dt
import os
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable


# ---- Time ---------------------------------------------------------------
def now() -> str:
    n = _dt.datetime.now()
    return n.strftime("%A, %d %B %Y, %I:%M %p")


def today() -> str:
    return _dt.date.today().strftime("%A, %d %B %Y")


# ---- Weather (wttr.in — free, no API key) -------------------------------
def weather(city: str = "") -> str:
    location = urllib.parse.quote(city.strip())
    url = f"https://wttr.in/{location}?format=3"
    try:
        with urllib.request.urlopen(url, timeout=8) as r:
            return r.read().decode("utf-8", errors="ignore").strip()
    except Exception as e:
        return f"Couldn't fetch weather: {e}"


# ---- Wikipedia summary --------------------------------------------------
def wiki(topic: str) -> str:
    if not topic.strip():
        return "Need a topic."
    title = urllib.parse.quote(topic.strip().replace(" ", "_"))
    url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{title}"
    try:
        with urllib.request.urlopen(url, timeout=8) as r:
            import json
            data = json.loads(r.read().decode("utf-8"))
        return data.get("extract", "No summary available.")[:1200]
    except Exception as e:
        return f"Wikipedia lookup failed: {e}"


# ---- Clipboard ----------------------------------------------------------
def clipboard_get() -> str:
    try:
        import pyperclip
        return pyperclip.paste() or ""
    except ImportError:
        # PowerShell fallback on Windows
        if os.name == "nt":
            r = subprocess.run(
                ["powershell", "-NoProfile", "-Command", "Get-Clipboard"],
                capture_output=True, text=True, timeout=5,
            )
            return r.stdout.rstrip("\r\n")
        return "(pyperclip not installed)"


def clipboard_set(text: str) -> str:
    try:
        import pyperclip
        pyperclip.copy(text)
        return "Copied to clipboard."
    except ImportError:
        if os.name == "nt":
            subprocess.run(
                ["powershell", "-NoProfile", "-Command", "Set-Clipboard", "-Value", text],
                check=False, timeout=5,
            )
            return "Copied to clipboard."
        return "(pyperclip not installed)"


# ---- Screenshot ---------------------------------------------------------
def screenshot(directory: str = "") -> str:
    out_dir = Path(directory or Path.home() / "Pictures" / "NeoJarvis")
    out_dir.mkdir(parents=True, exist_ok=True)
    fname = out_dir / f"screen_{_dt.datetime.now():%Y%m%d_%H%M%S}.png"
    try:
        import pyautogui
        pyautogui.screenshot(str(fname))
        return f"Saved {fname}"
    except Exception as e:
        return f"Screenshot failed: {e}"


# ---- Volume (Windows: virtual key presses) ------------------------------
def volume(action: str, steps: int = 3) -> str:
    """action: up | down | mute"""
    action = (action or "").lower().strip()
    if action not in {"up", "down", "mute"}:
        return "Use up, down, or mute."
    try:
        import pyautogui
        key = {"up": "volumeup", "down": "volumedown", "mute": "volumemute"}[action]
        pyautogui.press(key, presses=1 if action == "mute" else max(1, min(steps, 20)))
        return f"Volume {action}."
    except Exception as e:
        return f"Volume control failed: {e}"


# ---- Translation (LLM-based) -------------------------------------------
def translate(text: str, target_language: str = "English") -> str:
    """Translate text to a target language via Groq."""
    try:
        from groq import Groq
        from ..config import config as _cfg
    except Exception as e:
        return f"Translation unavailable: {e}"

    if not text.strip():
        return "Nothing to translate."
    client = Groq(api_key=_cfg.groq_api_key)
    try:
        resp = client.chat.completions.create(
            model=_cfg.groq_llm_model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        f"Translate the user's text into {target_language}. "
                        "Reply with ONLY the translation — no quotes, no notes."
                    ),
                },
                {"role": "user", "content": text},
            ],
            temperature=0.2,
            max_tokens=400,
        )
        return (resp.choices[0].message.content or "").strip()
    except Exception as e:
        return f"Translate failed: {e}"


# ---- News headlines (Hacker News top, no API key) -----------------------
def news(topic: str = "", limit: int = 8) -> str:
    """Fetch top Hacker News headlines, optionally filtered by topic substring."""
    try:
        with urllib.request.urlopen(
            "https://hacker-news.firebaseio.com/v0/topstories.json", timeout=8
        ) as r:
            import json as _json
            ids = _json.loads(r.read().decode("utf-8"))[:30]
    except Exception as e:
        return f"News fetch failed: {e}"

    sub = topic.strip().lower()
    items = []
    for sid in ids:
        try:
            with urllib.request.urlopen(
                f"https://hacker-news.firebaseio.com/v0/item/{sid}.json", timeout=5
            ) as r:
                import json as _json
                story = _json.loads(r.read().decode("utf-8"))
            title = story.get("title") or ""
            if sub and sub not in title.lower():
                continue
            items.append(f"- {title} ({story.get('score', 0)} pts) {story.get('url', '')}".strip())
            if len(items) >= max(1, min(limit, 20)):
                break
        except Exception:
            continue
    return "\n".join(items) if items else "No matching stories."


# ---- Web fetch + summarize ---------------------------------------------
def _fetch_text(url: str, max_chars: int = 8000) -> str:
    """GET a URL and return plaintext with HTML stripped."""
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 NeoJarvis"})
    with urllib.request.urlopen(req, timeout=12) as r:
        raw = r.read().decode("utf-8", errors="ignore")
    import re
    # strip script/style
    raw = re.sub(r"<(script|style).*?>.*?</\1>", " ", raw, flags=re.S | re.I)
    raw = re.sub(r"<[^>]+>", " ", raw)
    raw = re.sub(r"\s+", " ", raw)
    return raw.strip()[:max_chars]


def summarize_url(url: str, focus: str = "") -> str:
    """Fetch a webpage and summarize it via Groq."""
    try:
        from groq import Groq
        from ..config import config as _cfg
    except Exception as e:
        return f"Summarize unavailable: {e}"

    try:
        body = _fetch_text(url)
    except Exception as e:
        return f"Couldn't fetch {url}: {e}"
    if not body:
        return "Empty page."

    instr = (
        f"Summarize this webpage in 4-6 short bullets. {focus}".strip()
        if focus
        else "Summarize this webpage in 4-6 short bullets."
    )
    client = Groq(api_key=_cfg.groq_api_key)
    try:
        resp = client.chat.completions.create(
            model=_cfg.groq_llm_model,
            messages=[
                {"role": "system", "content": instr},
                {"role": "user", "content": body},
            ],
            temperature=0.3,
            max_tokens=500,
        )
        return (resp.choices[0].message.content or "").strip()
    except Exception as e:
        return f"Summary failed: {e}"


# ---- Stock price (Yahoo Finance, no key) -------------------------------
def stock_price(symbol: str) -> str:
    """Get current price of a stock by ticker symbol (e.g. AAPL, TSLA)."""
    sym = symbol.strip().upper()
    if not sym:
        return "Need a ticker symbol."
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8) as r:
            import json
            data = json.loads(r.read().decode("utf-8"))
        meta = (data.get("chart", {}).get("result") or [{}])[0].get("meta", {})
        if not meta:
            return f"No data for {sym}."
        price = meta.get("regularMarketPrice")
        prev = meta.get("chartPreviousClose") or meta.get("previousClose") or 0
        cur = meta.get("currency", "")
        change = (price - prev) if (price and prev) else 0
        pct = (change / prev * 100) if prev else 0
        arrow = "▲" if change >= 0 else "▼"
        return f"{sym}: {price:.2f} {cur} {arrow} {abs(change):.2f} ({pct:+.2f}%)"
    except Exception as e:
        return f"Lookup failed: {e}"


# ---- Crypto price (CoinGecko) ------------------------------------------
def crypto_price(coin: str, vs: str = "usd") -> str:
    """Get crypto price by id or common name (bitcoin, ethereum, solana, ...)."""
    name = coin.strip().lower()
    aliases = {
        "btc": "bitcoin", "eth": "ethereum", "sol": "solana", "doge": "dogecoin",
        "ada": "cardano", "xrp": "ripple", "bnb": "binancecoin", "matic": "matic-network",
        "ltc": "litecoin", "avax": "avalanche-2", "dot": "polkadot",
    }
    cid = aliases.get(name, name)
    url = (
        f"https://api.coingecko.com/api/v3/simple/price?"
        f"ids={urllib.parse.quote(cid)}&vs_currencies={urllib.parse.quote(vs.lower())}"
        "&include_24hr_change=true"
    )
    try:
        with urllib.request.urlopen(url, timeout=8) as r:
            import json
            data = json.loads(r.read().decode("utf-8"))
        info = data.get(cid)
        if not info:
            return f"Unknown coin '{coin}'."
        price = info.get(vs.lower())
        chg = info.get(f"{vs.lower()}_24h_change", 0)
        arrow = "▲" if chg >= 0 else "▼"
        return f"{cid.upper()}: {price} {vs.upper()} {arrow} {abs(chg):.2f}% (24h)"
    except Exception as e:
        return f"Lookup failed: {e}"


# ---- Currency conversion (Frankfurter, no key) -------------------------
def convert_currency(amount: float, from_cur: str, to_cur: str) -> str:
    """Convert an amount between currencies."""
    f = (from_cur or "").upper().strip()
    t = (to_cur or "").upper().strip()
    if not (f and t):
        return "Need source and target currency codes."
    url = f"https://api.frankfurter.app/latest?amount={amount}&from={f}&to={t}"
    try:
        with urllib.request.urlopen(url, timeout=8) as r:
            import json
            data = json.loads(r.read().decode("utf-8"))
        rates = data.get("rates", {})
        if t not in rates:
            return f"Couldn't convert {f}→{t}."
        return f"{amount} {f} = {rates[t]} {t}"
    except Exception as e:
        return f"Currency lookup failed: {e}"


# ---- Unit conversion (small but practical) -----------------------------
_UNIT_CONV: dict[tuple[str, str], Callable[[float], float]] = {}  # type: ignore[name-defined]


def _add_unit(src: str, dst: str, fn) -> None:
    _UNIT_CONV[(src.lower(), dst.lower())] = fn


# length
_add_unit("km", "mi", lambda x: x * 0.621371)
_add_unit("mi", "km", lambda x: x / 0.621371)
_add_unit("m", "ft", lambda x: x * 3.28084)
_add_unit("ft", "m", lambda x: x / 3.28084)
_add_unit("cm", "in", lambda x: x / 2.54)
_add_unit("in", "cm", lambda x: x * 2.54)
# mass
_add_unit("kg", "lb", lambda x: x * 2.20462)
_add_unit("lb", "kg", lambda x: x / 2.20462)
_add_unit("g", "oz", lambda x: x / 28.3495)
_add_unit("oz", "g", lambda x: x * 28.3495)
# volume
_add_unit("l", "gal", lambda x: x * 0.264172)
_add_unit("gal", "l", lambda x: x / 0.264172)
_add_unit("ml", "floz", lambda x: x / 29.5735)
_add_unit("floz", "ml", lambda x: x * 29.5735)
# temperature
_add_unit("c", "f", lambda x: x * 9 / 5 + 32)
_add_unit("f", "c", lambda x: (x - 32) * 5 / 9)
_add_unit("c", "k", lambda x: x + 273.15)
_add_unit("k", "c", lambda x: x - 273.15)
# speed
_add_unit("kmh", "mph", lambda x: x * 0.621371)
_add_unit("mph", "kmh", lambda x: x / 0.621371)


def convert_unit(amount: float, from_unit: str, to_unit: str) -> str:
    f = (from_unit or "").lower().strip().replace("/", "").replace("°", "")
    t = (to_unit or "").lower().strip().replace("/", "").replace("°", "")
    aliases = {
        "kilometers": "km", "kilometres": "km", "miles": "mi",
        "meters": "m", "metres": "m", "feet": "ft", "foot": "ft",
        "inches": "in", "inch": "in", "centimeters": "cm", "centimetres": "cm",
        "kilograms": "kg", "kilo": "kg", "kilos": "kg", "pounds": "lb", "lbs": "lb",
        "grams": "g", "ounces": "oz",
        "liters": "l", "litres": "l", "gallons": "gal", "millilitres": "ml", "milliliters": "ml",
        "celsius": "c", "fahrenheit": "f", "kelvin": "k",
        "kph": "kmh", "kmph": "kmh",
    }
    f, t = aliases.get(f, f), aliases.get(t, t)
    fn = _UNIT_CONV.get((f, t))
    if fn is None:
        return f"Don't know how to convert {from_unit}→{to_unit}."
    try:
        return f"{amount} {f} = {fn(float(amount)):.4g} {t}"
    except Exception as e:
        return f"Convert failed: {e}"


# ---- Dictionary (Free Dictionary API) ----------------------------------
def define_word(word: str) -> str:
    """Look up a word's meaning."""
    w = (word or "").strip()
    if not w:
        return "Need a word."
    url = f"https://api.dictionaryapi.dev/api/v2/entries/en/{urllib.parse.quote(w)}"
    try:
        with urllib.request.urlopen(url, timeout=8) as r:
            import json
            data = json.loads(r.read().decode("utf-8"))
        if not isinstance(data, list) or not data:
            return f"No definition found for '{w}'."
        out = []
        for entry in data[:1]:
            for meaning in entry.get("meanings", [])[:3]:
                pos = meaning.get("partOfSpeech", "")
                defs = meaning.get("definitions", [])
                if defs:
                    out.append(f"({pos}) {defs[0].get('definition', '').strip()}")
        return f"{w}: " + " | ".join(out) if out else f"No definition for '{w}'."
    except Exception as e:
        return f"Dictionary lookup failed: {e}"


# ---- Password generator -------------------------------------------------
def generate_password(length: int = 16, symbols: bool = True) -> str:
    import secrets
    import string

    n = max(8, min(int(length), 64))
    alphabet = string.ascii_letters + string.digits
    if symbols:
        alphabet += "!@#$%^&*()-_=+[]{}"
    return "".join(secrets.choice(alphabet) for _ in range(n))


# ---- Compose email (mailto) --------------------------------------------
def compose_email(to: str, subject: str = "", body: str = "") -> str:
    """Open the user's default email client with a prefilled message."""
    import webbrowser

    params = []
    if subject:
        params.append(f"subject={urllib.parse.quote(subject)}")
    if body:
        params.append(f"body={urllib.parse.quote(body)}")
    qs = ("?" + "&".join(params)) if params else ""
    url = f"mailto:{urllib.parse.quote(to.strip())}{qs}"
    webbrowser.open(url)
    return f"Drafting email to {to}."


# ---- PDF read -----------------------------------------------------------
def pdf_read(path: str, max_chars: int = 8000) -> str:
    """Extract text from a local PDF."""
    try:
        from pypdf import PdfReader  # type: ignore
    except ImportError:
        return "Install pypdf to read PDFs: pip install pypdf"
    p = Path(os.path.expanduser(path))
    if not p.exists():
        return f"No file at {p}"
    try:
        reader = PdfReader(str(p))
        text = "\n".join((page.extract_text() or "") for page in reader.pages)
        return text[:max_chars] or "(empty)"
    except Exception as e:
        return f"PDF read failed: {e}"


def pdf_ask(path: str, question: str) -> str:
    """Read a PDF and ask the LLM a question about it."""
    text = pdf_read(path, max_chars=12000)
    if text.startswith("Install ") or text.startswith("No file ") or text.startswith("PDF read failed"):
        return text
    try:
        from groq import Groq
        from ..config import config as _cfg
    except Exception as e:
        return f"LLM unavailable: {e}"
    client = Groq(api_key=_cfg.groq_api_key)
    try:
        resp = client.chat.completions.create(
            model=_cfg.groq_llm_model,
            messages=[
                {"role": "system",
                 "content": "Answer the user's question using ONLY the document below. "
                            "If the answer isn't in it, say so."},
                {"role": "user",
                 "content": f"Question: {question}\n\n--- Document ---\n{text}"},
            ],
            temperature=0.2,
            max_tokens=500,
        )
        return (resp.choices[0].message.content or "").strip()
    except Exception as e:
        return f"PDF question failed: {e}"


# ---- IP / network info --------------------------------------------------
def ip_info() -> str:
    """Get public IP and rough location."""
    try:
        with urllib.request.urlopen("https://ipinfo.io/json", timeout=6) as r:
            import json
            d = json.loads(r.read().decode("utf-8"))
        bits = [d.get("ip", "?"), d.get("city", ""), d.get("region", ""),
                d.get("country", ""), d.get("org", "")]
        return " | ".join([b for b in bits if b])
    except Exception as e:
        return f"IP lookup failed: {e}"


# ---- Diagnostics --------------------------------------------------------
def diagnostics() -> str:
    """Comprehensive system + integration health check."""
    import shutil

    import psutil

    lines: list[str] = ["--- Diagnostics ---"]

    # System
    cpu = psutil.cpu_percent(interval=0.3)
    vm = psutil.virtual_memory()
    lines.append(f"CPU: {cpu:.0f}%")
    lines.append(f"RAM: {vm.percent:.0f}% ({vm.used // (1024**2)}MB / {vm.total // (1024**2)}MB)")
    try:
        d = shutil.disk_usage("C:\\" if os.name == "nt" else "/")
        lines.append(f"Disk: {d.used * 100 // d.total}% used "
                      f"({d.free // (1024**3)} GB free)")
    except Exception:
        pass
    b = psutil.sensors_battery()
    if b:
        lines.append(f"Battery: {int(b.percent)}% "
                      f"({'plugged' if b.power_plugged else 'on battery'})")

    # Network
    try:
        with urllib.request.urlopen("https://www.google.com", timeout=4) as r:
            lines.append(f"Network: online (HTTP {r.status})")
    except Exception as e:
        lines.append(f"Network: trouble ({e})")

    # Groq reachability
    try:
        from ..config import config as _cfg
        if _cfg.groq_api_key:
            req = urllib.request.Request(
                "https://api.groq.com/openai/v1/models",
                headers={"Authorization": f"Bearer {_cfg.groq_api_key}"},
            )
            with urllib.request.urlopen(req, timeout=5):
                lines.append("Groq API: reachable")
        else:
            lines.append("Groq API: no key configured")
    except Exception as e:
        lines.append(f"Groq API: {e}")

    # Qdrant
    try:
        from ..config import config as _cfg
        with urllib.request.urlopen(_cfg.qdrant_url + "/", timeout=3):
            lines.append("Qdrant: up")
    except Exception as e:
        lines.append(f"Qdrant: down ({e})")

    lines.append("--- End diagnostics ---")
    return "\n".join(lines)


# ---- Safe math eval -----------------------------------------------------
def calculate(expr: str) -> str:
    """Evaluate a basic arithmetic expression safely."""
    import ast
    import operator as op

    ops = {
        ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.Div: op.truediv,
        ast.FloorDiv: op.floordiv, ast.Mod: op.mod, ast.Pow: op.pow,
        ast.USub: op.neg, ast.UAdd: op.pos,
    }

    def _eval(node):
        if isinstance(node, ast.Num):
            return node.n
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in ops:
            return ops[type(node.op)](_eval(node.left), _eval(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in ops:
            return ops[type(node.op)](_eval(node.operand))
        raise ValueError("unsupported expression")

    try:
        tree = ast.parse(expr, mode="eval")
        result = _eval(tree.body)
        return f"{expr} = {result}"
    except Exception as e:
        return f"Can't compute: {e}"
