"""Central configuration loaded from environment."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")


def _bool(v: str | None, default: bool = False) -> bool:
    if v is None:
        return default
    return v.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Config:
    groq_api_key: str = os.getenv("GROQ_API_KEY", "")
    groq_llm_model: str = os.getenv("GROQ_LLM_MODEL", "llama-3.3-70b-versatile")
    groq_stt_model: str = os.getenv("GROQ_STT_MODEL", "whisper-large-v3")
    groq_vision_model: str = os.getenv(
        "GROQ_VISION_MODEL", "meta-llama/llama-4-scout-17b-16e-instruct"
    )

    aliases_path: str = os.getenv(
        "ALIASES_PATH", str(Path.home() / ".neojarvis" / "aliases.json")
    )
    history_path: str = os.getenv(
        "HISTORY_PATH", str(Path.home() / ".neojarvis" / "history.json")
    )

    qdrant_url: str = os.getenv("QDRANT_URL", "http://localhost:6333")
    qdrant_collection: str = os.getenv("QDRANT_COLLECTION", "neojarvis_memory")

    embedding_model_path: str = os.getenv(
        "EMBEDDING_MODEL_PATH", str(ROOT / "models" / "bge-m3")
    )
    embedding_dim: int = int(os.getenv("EMBEDDING_DIM", "1024"))

    piper_exe: str = os.getenv("PIPER_EXE", "")
    piper_voice: str = os.getenv("PIPER_VOICE", "")

    voice_enabled: bool = _bool(os.getenv("VOICE_ENABLED"), False)
    wake_word: str = os.getenv("WAKE_WORD", "neo").lower()

    root: Path = ROOT


config = Config()
