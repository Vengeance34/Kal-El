"""Vision tool — capture the screen and send it to Groq's vision model."""
from __future__ import annotations

import base64
import io
import tempfile
from pathlib import Path

from ..config import config


def _grab_screenshot_bytes() -> bytes:
    """Capture the primary screen and return PNG bytes."""
    try:
        import pyautogui

        img = pyautogui.screenshot()
    except Exception:
        from PIL import ImageGrab  # type: ignore

        img = ImageGrab.grab()
    buf = io.BytesIO()
    # Cap at 1600px wide to keep token cost reasonable
    if img.width > 1600:
        ratio = 1600 / img.width
        img = img.resize((1600, int(img.height * ratio)))
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def describe_screen(prompt: str = "") -> str:
    """Take a screenshot and ask the vision model to describe / answer about it."""
    from groq import Groq

    if not config.groq_api_key:
        return "GROQ_API_KEY missing."

    png = _grab_screenshot_bytes()
    b64 = base64.b64encode(png).decode("ascii")
    user_text = (
        prompt.strip()
        or "Describe what's currently on the user's screen in 2-3 short sentences. "
        "Be specific — name apps, windows, or content if visible."
    )

    client = Groq(api_key=config.groq_api_key)
    try:
        resp = client.chat.completions.create(
            model=config.groq_vision_model,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": user_text},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/png;base64,{b64}"},
                        },
                    ],
                }
            ],
            temperature=0.3,
            max_tokens=400,
        )
        return (resp.choices[0].message.content or "").strip()
    except Exception as e:
        return f"Vision call failed: {e}"


def save_screenshot() -> str:
    """Save the current screen to a temp PNG and return the path."""
    out_dir = Path.home() / "Pictures" / "NeoJarvis"
    out_dir.mkdir(parents=True, exist_ok=True)
    import datetime as _dt

    fname = out_dir / f"screen_{_dt.datetime.now():%Y%m%d_%H%M%S}.png"
    with open(fname, "wb") as f:
        f.write(_grab_screenshot_bytes())
    return str(fname)
