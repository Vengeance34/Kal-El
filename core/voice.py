"""Voice I/O — STT via Groq Whisper, TTS via Piper or pyttsx3 fallback."""
from __future__ import annotations

import io
import subprocess
import tempfile
from pathlib import Path

from ..config import config

SAMPLERATE = 16000
FRAME_MS = 30
FRAME_SAMPLES = SAMPLERATE * FRAME_MS // 1000


def record_until_silence(
    max_seconds: float = 15.0,
    silence_seconds: float = 1.2,
    start_timeout: float = 6.0,
) -> bytes | None:
    """Record from mic until trailing silence is detected.

    Returns WAV bytes, or None if no speech happened within start_timeout.
    Uses simple RMS-based VAD with ambient calibration.
    """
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


# ---- TTS ----------------------------------------------------------------
_pyttsx_engine = None
_tts_backend: str | None = None  # cached backend name once probed
_tts_last_error: str | None = None


def tts_status() -> str:
    """Human-readable status of which TTS backend will be used."""
    backend = _probe_backend()
    if backend == "piper":
        return "TTS: Piper"
    if backend == "pyttsx3":
        return "TTS: pyttsx3 (Windows SAPI)"
    if backend == "powershell":
        return "TTS: PowerShell SAPI fallback"
    return f"TTS: disabled — {_tts_last_error or 'no backend available'}"


def speak(text: str) -> bool:
    """Speak text. Returns True if anything actually played.

    Tries: Piper → pyttsx3 → PowerShell SAPI (Windows). Errors are surfaced
    via _tts_last_error rather than swallowed silently.
    """
    global _tts_last_error
    if not text:
        return False
    backend = _probe_backend()
    try:
        if backend == "piper":
            _piper_speak(text)
            return True
        if backend == "pyttsx3":
            _pyttsx_speak(text)
            return True
        if backend == "powershell":
            _powershell_speak(text)
            return True
    except Exception as e:
        _tts_last_error = f"{backend} failed: {e}"
        # try the next fallback once
        if backend == "pyttsx3":
            try:
                _powershell_speak(text)
                return True
            except Exception as e2:
                _tts_last_error = f"pyttsx3 failed: {e}; powershell failed: {e2}"
    return False


def _probe_backend() -> str | None:
    """Return the first TTS backend that looks usable. Cached."""
    global _tts_backend, _tts_last_error
    if _tts_backend is not None:
        return _tts_backend

    if config.piper_exe and config.piper_voice:
        _tts_backend = "piper"
        return _tts_backend

    try:
        import pyttsx3  # noqa: F401

        _tts_backend = "pyttsx3"
        return _tts_backend
    except Exception as e:
        _tts_last_error = f"pyttsx3 unavailable: {e}"

    import sys

    if sys.platform.startswith("win"):
        _tts_backend = "powershell"
        return _tts_backend

    _tts_backend = None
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


def _pyttsx_speak(text: str) -> None:
    global _pyttsx_engine
    if _pyttsx_engine is None:
        import pyttsx3

        _pyttsx_engine = pyttsx3.init()
        _pyttsx_engine.setProperty("rate", 185)
        _pyttsx_engine.setProperty("volume", 1.0)
    _pyttsx_engine.say(text)
    _pyttsx_engine.runAndWait()


def _powershell_speak(text: str) -> None:
    """Windows-only fallback using built-in System.Speech via PowerShell."""
    safe = text.replace("'", "''")
    ps_cmd = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "$s.Rate = 1; "
        f"$s.Speak('{safe}');"
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps_cmd],
        check=True,
        capture_output=True,
        timeout=60,
    )
