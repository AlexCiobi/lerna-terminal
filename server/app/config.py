"""Settings, read from the environment (and server/.env)."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)


def _load_env() -> None:
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


_load_env()

LLM_URL = os.environ.get("LLM_URL", "http://localhost:11434")
LLM_KEY = os.environ.get("LLM_KEY", "local")
LLM_MODEL = os.environ.get("LLM_MODEL", "qwen3.8:27b")

SPEECH_URL = os.environ.get("SPEECH_URL", "http://localhost:8000")
STT_MODEL = os.environ.get("STT_MODEL", "Systran/faster-whisper-large-v3")

ELEVENLABS_KEY = os.environ.get("ELEVENLABS_API_KEY", "")
# LiveKit Inference (Receptio's LiveKit project): Speechmatics linden-1, the transcriber that heard his Romanian best.
LIVEKIT_KEY = os.environ.get("LIVEKIT_INFERENCE_API_KEY", "")
LIVEKIT_SECRET = os.environ.get("LIVEKIT_INFERENCE_API_SECRET", "")
# Soniox real-time STT (the transcriber that hears Romanian best on the Receptio phone line).
SONIOX_KEY = os.environ.get("SONIOX_API_KEY", "")
SONIOX_URL = os.environ.get("SONIOX_URL", "wss://stt-rt.soniox.com/transcribe-websocket")

DB_PATH = DATA / "terminal.db"
UPLOADS = DATA / "uploads"
UPLOADS.mkdir(exist_ok=True)

TZ = os.environ.get("TZ_NAME", "Europe/Bucharest")
ASSISTANT_NAME = os.environ.get("ASSISTANT_NAME", "Lerna")
