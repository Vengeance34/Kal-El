"""Voice I/O — STT via Groq Whisper, TTS via Piper / PowerShell SAPI / pyttsx3."""
from __future__ import annotations

import io
import os
import subprocess
import tempfile
from pathlib import Path

from ..config import config

SAMPLERATE = 16000
FRAME_MS = 30
FRAME_SAMPLES = SAMPLERATE * FRAME_MS // 1000


# =========================================================================
# STT (mic capture + Groq Whisper)
# =========================================================================
def record_until_silence(
    max_seconds: float = 15.0,
    silence_seconds: float = 1.2,
    start_timeout: float = 6.0,
) -> bytes | None:
    """Record from mic until trailing silence. Returns WAV bytes or None."""
    import numpy as np
    import sounddevice as sd
    import soundfile as sf

    threshold = _calibrate_noise()
    frames: list = []
    silent = 0
    voiced = 0
    silent_limit = int(silence_seconds * 1000 / FRAME_MS)
    max_frames = int(max_seconds * 1000 / FRAME_MS)
    start_limit = int(start_timeout * 1000 / FRAME_MS)
    started = False

    with sd.InputStream(
        samplerate=SAMPLERATE, channels=1, dtype="int16", blocksize=FRAME_SAMPLES
    ) as stream:
        for i in range(max_frames + start_limit):
            block, _ = stream.read(FRAME_SAMPLES)
            frame = block[:, 0]
            rms = float(np.sqrt(np.mean(frame.astype(np.float32) ** 2)))
            if not started:
                if rms > threshold:
                    started = True
                    voiced = 1
                    frames.append(frame)
                elif i >= start_limit:
                    return None
            else:
                frames.append(frame)
                if rms > threshold:
                    silent = 0
                    voiced += 1
                else:
                    silent += 1
                    if silent >= silent_limit:
                        break
                if len(frames) >= max_frames:
                    break

    if not frames or voiced < 5:
        return None
    audio = np.concatenate(frames)
    buf = io.BytesIO()
    sf.write(buf, audio, SAMPLERATE, format="WAV")
    return buf.getvalue()


def _calibrate_noise(seconds: float = 0.3) -> float:
    import numpy as np
    import sounddevice as sd

    rec = sd.rec(int(seconds * SAMPLERATE), samplerate=SAMPLERATE, channels=1, dtype="int16")
    sd.wait()
    rms = float(np.sqrt(np.mean(rec.astype(np.float32) ** 2)))
    return max(rms * 3.0, 350.0)


def stt_whisper(wav_bytes: bytes) -> str:
    """Transcribe WAV bytes via Groq Whisper."""
    from groq import Groq

    client = Groq(api_key=config.groq_api_key)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        f.write(wav_bytes)
        path = f.name
    try:
        with open(path, "rb") as af:
            result = client.audio.transcriptions.create(
                file=(Path(path).name, af.read()),
                model=config.groq_stt_model,
            )
        return (result.text or "").strip()
    finally:
        Path(path).unlink(missing_ok=True)


# =========================================================================
# TTS — PowerShell SAPI primary on Windows (most reliable),
# Piper if configured, pyttsx3 as last-resort fallback.
# =========================================================================
_tts_backend: str | None = None
_tts_last_error: str | None = None
_tts_voice_hint: str = ""   # substring matched against installed SAPI voice name


def set_voice(name_substring: str) -> str:
    """Set preferred SAPI voice by name substring (e.g. 'David', 'Zira', 'George')."""
    global _tts_voice_hint
    _tts_voice_hint = (name_substring or "").strip()
    return f"Voice preference: '{_tts_voice_hint}'." if _tts_voice_hint else "Voice preference cleared."


def list_voices() -> str:
    """List installed SAPI voices on Windows."""
    if os.name != "nt":
        return "(SAPI voice listing is Windows-only)"
    ps = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "$s.GetInstalledVoices() | ForEach-Object { $_.VoiceInfo.Name }"
    )
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps],
            check=True, capture_output=True, text=True, timeout=10,
        )
        return r.stdout.strip() or "(no voices found)"
    except Exception as e:
        return f"Voice listing failed: {e}"


def tts_status() -> str:
    backend = _probe_backend()
    label = {
        "piper": "Piper",
        "powershell": "Windows SAPI (PowerShell)",
        "pyttsx3": "pyttsx3",
    }.get(backend or "", "disabled")
    if backend is None:
        return f"TTS: disabled — {_tts_last_error or 'no backend available'}"
    extra = f" — last error: {_tts_last_error}" if _tts_last_error else ""
    return f"TTS: {label}{extra}"


def speak(text: str) -> bool:
    """Speak text. Returns True if anything actually played."""
    global _tts_last_error
    if not text:
        return False
    text = text.strip()
    if not text:
        return False

    backend = _probe_backend()
    order: list[str] = []
    if backend:
        order.append(backend)
    # always have PowerShell as a safety net on Windows
    if os.name == "nt" and "powershell" not in order:
        order.append("powershell")
    if "pyttsx3" not in order:
        order.append("pyttsx3")

    for b in order:
        try:
            if b == "piper":
                _piper_speak(text)
            elif b == "powershell":
                _powershell_speak(text)
            elif b == "pyttsx3":
                _pyttsx_speak(text)
            else:
                continue
            return True
        except Exception as e:
            _tts_last_error = f"{b} failed: {e}"
            continue
    return False


def _probe_backend() -> str | None:
    """Pick best available backend. Cached after first probe."""
    global _tts_backend, _tts_last_error
    if _tts_backend is not None:
        return _tts_backend

    forced = (os.getenv("TTS_BACKEND") or "").strip().lower()
    if forced in {"piper", "powershell", "pyttsx3"}:
        _tts_backend = forced
        return _tts_backend

    if config.piper_exe and config.piper_voice:
        _tts_backend = "piper"
        return _tts_backend

    # PowerShell SAPI is preferred on Windows: no engine state, no install.
    if os.name == "nt":
        _tts_backend = "powershell"
        return _tts_backend

    try:
        import pyttsx3  # noqa: F401

        _tts_backend = "pyttsx3"
        return _tts_backend
    except Exception as e:
        _tts_last_error = f"pyttsx3 unavailable: {e}"

    return None


def _piper_speak(text: str) -> None:
    import sounddevice as sd
    import soundfile as sf

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        out = f.name
    try:
        subprocess.run(
            [config.piper_exe, "-m", config.piper_voice, "-f", out],
            input=text.encode("utf-8"),
            check=True,
        )
        data, sr = sf.read(out, dtype="float32")
        sd.play(data, sr)
        sd.wait()
    finally:
        Path(out).unlink(missing_ok=True)


def _powershell_speak(text: str) -> None:
    """Windows: built-in System.Speech via PowerShell. Fresh process each call → reliable."""
    safe = text.replace("'", "''")
    voice_select = ""
    if _tts_voice_hint:
        hint = _tts_voice_hint.replace("'", "''")
        voice_select = (
            "$pick = $s.GetInstalledVoices() | "
            f"Where-Object {{ $_.VoiceInfo.Name -like '*{hint}*' }} | "
            "Select-Object -First 1; "
            "if ($pick) { $s.SelectVoice($pick.VoiceInfo.Name); }"
        )
    ps_cmd = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        f"{voice_select} "
        "$s.Rate = 1; "
        f"$s.Speak('{safe}');"
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps_cmd],
        check=True,
        capture_output=True,
        timeout=120,
    )


def _pyttsx_speak(text: str) -> None:
    """Fresh engine per call — avoids the 'speaks once then dies' bug."""
    import pyttsx3

    engine = pyttsx3.init()
    try:
        engine.setProperty("rate", 185)
        engine.setProperty("volume", 1.0)
        engine.say(text)
        engine.runAndWait()
    finally:
        try:
            engine.stop()
        except Exception:
            pass
        del engine
