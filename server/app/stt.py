"""Speech to text.

Live: Speechmatics linden-1 through LiveKit Inference, streamed while A is held (28 Oct, his hardest clips:
the only one to hear "vreau să mă bat cu cineva", "șmecher", "educație sexuală"; Whisper, Deepgram, Scribe,
xAI and AssemblyAI all missed them). It is set to Romanian, so ElevenLabs Scribe v2 (language detected)
runs on the same clip and wins when he spoke English. Whisper on the home PC is the last fallback."""

from __future__ import annotations

import array
import asyncio
import base64
import hashlib
import hmac
import json
import io
import logging
import math
import re
import time
import wave

import httpx
import websockets

from .config import ASSISTANT_NAME, ELEVENLABS_KEY, LIVEKIT_KEY, LIVEKIT_SECRET, SONIOX_KEY, SONIOX_URL, SPEECH_URL, STT_MODEL

log = logging.getLogger("stt")

# Whisper often "hears" these on silence or noise (the endings of YouTube videos it learned from).
_HALLUCINATIONS = {"", "mulțumesc.", "mulțumesc!", "...", "."}
_HALLUCINATION_RE = re.compile(
    r"vizionare|abona[țt]i|abonea?z[ăa]|subtitr|like\b.*share|nu uita[țt]i|ne vedem (data|în) viitoare|"
    r"thanks? (you )?for watching|subscribe",
    re.I,
)

# Words Whisper is told to expect (after any quiz terms). Kept short: a long list gets recited on noise.
HINT = f"{ASSISTANT_NAME}, ascultă-mă la lecție, am test, temă. Pune-mi muzică: reggae, rap, rock, lo-fi."

# Loudest 100 ms of a push-to-talk below this is not speech: a muted or missing mic, or room hiss.
# Real recordings so far: 2000-10000; a muted mic gives exactly 0.
QUIET = 300
# Below this a clip is mostly noise; real speech so far peaks at 2000+.
SOFT = 1200


def level(pcm: bytes) -> float:
    """RMS of the loudest 100 ms window (16 kHz PCM16)."""
    a = array.array("h", pcm[: len(pcm) // 2 * 2])
    win, best = 1600, 0.0
    for i in range(0, max(1, len(a) - win + 1), 800):
        chunk = a[i : i + win]
        if chunk:
            best = max(best, math.sqrt(sum(x * x for x in chunk) / len(chunk)))
    return best


def pcm_to_wav(pcm: bytes, rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    return buf.getvalue()


_ENGLISH: dict[str, str] = {}  # the language Scribe heard on the last clip

# Words Scribe should expect, on top of the lesson's own terms during a quiz.
KEYTERMS = [ASSISTANT_NAME, "reggae", "lo-fi", "hip-hop", "Kanye West", "șmecher"]


def _livekit_token() -> str:
    """A LiveKit access token allowed to use Inference (HS256 JWT, what livekit-api would make)."""
    b64 = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=").decode()  # noqa: E731
    now = int(time.time())
    head = b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    body = b64(json.dumps({"inference": {"perform": True}, "sub": "lerna", "iss": LIVEKIT_KEY, "nbf": now - 5, "exp": now + 600}).encode())
    sig = b64(hmac.new(LIVEKIT_SECRET.encode(), f"{head}.{body}".encode(), hashlib.sha256).digest())
    return f"{head}.{body}.{sig}"


class Live:
    """One push-to-talk streamed to Speechmatics linden-1 while A is held; finish() gives the text ~0.2 s after release."""

    URL = "wss://agent-gateway.livekit.cloud/v1/stt?model=speechmatics%2Flinden-1"

    def __init__(self) -> None:
        self.queue: asyncio.Queue[bytes | None] = asyncio.Queue()
        self.finals: list[str] = []
        self.failed = not (LIVEKIT_KEY and LIVEKIT_SECRET)
        self._finalized = asyncio.Event()
        self._released = False  # our session.finalize was sent: the next "finalized" is the end of his turn
        self._released_at = 0.0
        self._task = None if self.failed else asyncio.create_task(self._run())

    def push(self, pcm: bytes) -> None:
        if not self.failed:
            self.queue.put_nowait(pcm)

    async def _run(self) -> None:
        try:
            async with websockets.connect(self.URL, max_size=None, open_timeout=5, additional_headers={
                    "Authorization": f"Bearer {_livekit_token()}", "User-Agent": "Lerna/0.1"}) as ws:
                await ws.send(json.dumps({"type": "session.create", "model": "speechmatics/linden-1",
                                          "settings": {"sample_rate": "16000", "encoding": "pcm_s16le", "language": "ro", "extra": {}}}))
                recv = asyncio.create_task(self._recv(ws))
                while (pcm := await self.queue.get()) is not None:
                    await ws.send(json.dumps({"type": "input_audio", "audio": base64.b64encode(pcm).decode()}))
                # 0.6 s of silence: without it the last words wait ~2.8 s for the model to decide the sentence is over
                await ws.send(json.dumps({"type": "input_audio", "audio": base64.b64encode(b"\0" * 19200).decode()}))
                self._released, self._released_at = True, time.monotonic()
                await ws.send(json.dumps({"type": "session.finalize"}))
                await asyncio.wait_for(recv, 4)
        except Exception as e:  # noqa: BLE001 - any failure: the clip goes to Scribe instead
            log.error("speechmatics failed: %s", e)
            self.failed = True
        finally:
            self._finalized.set()

    async def _recv(self, ws) -> None:
        last = time.monotonic()
        while True:
            try:
                msg = await asyncio.wait_for(ws.recv(), 0.1)
            except TimeoutError:
                # after release the last words arrive within ~0.3 s; when the sentence was already closed during
                # a pause, no acknowledgement comes at all, so 0.6 s of quiet with text in hand means done
                if self._released and self.finals and time.monotonic() - max(last, self._released_at) > 0.6:
                    return
                continue
            last = time.monotonic()
            out = json.loads(msg)
            kind = out.get("type")
            if kind == "final_transcript" and out.get("transcript", "").strip():
                self.finals.append(out["transcript"].strip())  # one per sentence: a pause mid-turn closes one
            elif kind == "session.finalized" and self._released:
                return  # the finals of the last words come just before this acknowledgement
            elif kind == "error":
                raise RuntimeError(out.get("message", "error"))
            elif kind == "session.closed":
                return

    async def finish(self) -> str | None:
        """The transcript, or None when the stream failed."""
        if self._task is None:
            return None
        self.queue.put_nowait(None)
        try:
            await asyncio.wait_for(self._finalized.wait(), 5)
        except TimeoutError:
            self._task.cancel()
            return " ".join(self.finals).strip() or None
        return None if self.failed and not self.finals else " ".join(self.finals).strip()

    def cancel(self) -> None:
        if self._task and not self._task.done():
            self._task.cancel()


def _suspicious(text: str, seconds: float) -> bool:
    """Speechmatics is set to Romanian: English comes out as English words, or as far too few words."""
    from .tts import looks_english

    from .tts import _EN_WORDS

    words = text.lower().replace(".", " ").replace(",", " ").replace("?", " ").split()
    english = sum(w in _EN_WORDS for w in words)
    return not text or looks_english(text) or english >= 2 or (seconds > 2.5 and len(words) < seconds * 0.7)


_SONIOX_CONTEXT = ("Un elev de liceu din România vorbește cu Lerna, asistentul lui AI de pe birou: despre școală, lecții, "
                   "teste, teme, muzică și viața lui de adolescent, în limbaj de zi cu zi, cu argou. Uneori exersează engleza.")
_soniox_off = False  # set after an auth or balance error, so every turn doesn't wait on a dead account


async def _soniox(pcm: bytes, terms: list[str]) -> str | None:
    """Soniox stt-rt-v5 over its WebSocket: the whole clip, then end of audio, then the final text. None when it failed."""
    global _soniox_off
    if not SONIOX_KEY or _soniox_off:
        return None
    config = {
        "api_key": SONIOX_KEY, "model": "stt-rt-v5", "audio_format": "pcm_s16le", "sample_rate": 16000, "num_channels": 1,
        "language_hints": ["ro", "en"],
        "context": {"general": [{"key": "situatie", "value": _SONIOX_CONTEXT}],
                    "terms": [t for t in dict.fromkeys(KEYTERMS + terms) if t][:60]},
    }
    words: list[str] = []
    try:
        async with asyncio.timeout(12):
            async with websockets.connect(SONIOX_URL, max_size=None) as ws:
                await ws.send(json.dumps(config))
                for i in range(0, len(pcm), 32000):  # 1 s at a time
                    await ws.send(pcm[i : i + 32000])
                await ws.send(b"")  # end of audio
                async for msg in ws:
                    out = json.loads(msg)
                    if out.get("error_code"):
                        log.error("soniox: %s %s", out["error_code"], out.get("error_message"))
                        if out["error_code"] in (401, 402, 403):
                            _soniox_off = True
                        return None
                    words += [t["text"] for t in out.get("tokens", []) if t.get("is_final") and not t["text"].startswith("<")]
                    if out.get("finished"):
                        break
    except (OSError, TimeoutError, websockets.WebSocketException) as e:
        log.error("soniox failed: %s", e)
        return None
    return "".join(words).strip()


async def _scribe(pcm: bytes, terms: list[str]) -> str | None:
    """Scribe v2, language detected (Romanian, or English when he practises it). None when it failed."""
    if not ELEVENLABS_KEY:
        return None
    keyterms = [t for t in dict.fromkeys(KEYTERMS + terms) if t and len(t) < 50][:50]
    data: dict[str, str | list[str]] = {"model_id": "scribe_v2", "tag_audio_events": "false", "keyterms": keyterms}
    try:
        async with httpx.AsyncClient(timeout=15) as c:
            r = await c.post("https://api.elevenlabs.io/v1/speech-to-text", headers={"xi-api-key": ELEVENLABS_KEY},
                             data=data, files={"file": ("ptt.wav", pcm_to_wav(pcm), "audio/wav")})
            r.raise_for_status()
            out = r.json()
            if out.get("language_code") not in ("ron", "eng", "ro", "en"):  # a misdetection: ask again for Romanian
                r = await c.post("https://api.elevenlabs.io/v1/speech-to-text", headers={"xi-api-key": ELEVENLABS_KEY},
                                 data={**data, "language_code": "ron"}, files={"file": ("ptt.wav", pcm_to_wav(pcm), "audio/wav")})
                r.raise_for_status()
                out = r.json()
    except httpx.HTTPError as e:
        log.error("scribe failed, using whisper: %s", e)
        return None
    log.info("scribe: language %s", out.get("language_code"))
    _ENGLISH["last"] = out.get("language_code", "")
    return (out.get("text") or "").strip()


async def transcribe(pcm: bytes, prompt: str = "", gate: bool = True, terms: list[str] | None = None,
                     live: Live | None = None) -> str:
    """Transcript of a push-to-talk recording, Romanian or English ('' when nothing usable was said)."""
    if len(pcm) < 16000 * 2 * 0.3 or (gate and level(pcm) < QUIET):  # under 0.3 s, or no voice at all
        if live:
            live.cancel()
        if len(pcm) >= 16000 * 2 * 0.3:
            log.info("too quiet (%.0f), not sent to speech recognition", level(pcm))
        return ""
    if live is not None:
        scribe = asyncio.create_task(_scribe(pcm, terms or []))  # in parallel: decides when he spoke English
        text = await live.finish()
        log.info("speechmatics: %r", text)
        if text is not None and not _suspicious(text, len(pcm) / 32000):
            scribe.cancel()
            return "" if hallucinated(text, quiet=level(pcm) < SOFT) else fix_music_words(text)
        other = await scribe
        if other is not None and (_ENGLISH.get("last") == "eng" or not text):
            text = other
        elif text is None:
            text = other
        if text is not None:
            return "" if hallucinated(text, quiet=level(pcm) < SOFT) else fix_music_words(text)
    if gate:
        text = await _soniox(pcm, terms or [])
        if text is None:
            text = await _scribe(pcm, terms or [])
        if text is not None:
            return "" if hallucinated(text, quiet=level(pcm) < SOFT) else fix_music_words(text)
    files = {"file": ("ptt.wav", pcm_to_wav(pcm), "audio/wav")}
    base = {"model": STT_MODEL, "response_format": "verbose_json", "temperature": "0"}
    if prompt:
        base["prompt"] = prompt
    try:
        async with httpx.AsyncClient(timeout=30) as c:
            # Romanian or English, detected; anything else is a misdetection, so ask again for Romanian.
            r = await c.post(f"{SPEECH_URL}/v1/audio/transcriptions", files=files, data=base)
            r.raise_for_status()
            out = r.json()
            lang = (out.get("language") or "").lower()
            if lang not in ("ro", "romanian", "en", "english"):
                files = {"file": ("ptt.wav", pcm_to_wav(pcm), "audio/wav")}
                r = await c.post(f"{SPEECH_URL}/v1/audio/transcriptions", files=files, data={**base, "language": "ro"})
                r.raise_for_status()
                out = r.json()
            segs = out.get("segments") or []
            # a segment Whisper itself thinks is not speech (e.g. the prompt read back on noise)
            text = " ".join(x["text"].strip() for x in segs if x.get("no_speech_prob", 0) < 0.8).strip() if segs else out.get("text", "").strip()
            log.info("language %s", lang)
    except httpx.HTTPError as e:
        log.error("stt failed: %s", e)
        return ""
    return "" if hallucinated(text, quiet=level(pcm) < SOFT) else fix_music_words(text)


# Music words as Whisper spells them from Romanian speech ("reghe" -> "rege", which also means "king").
_MUSIC_CONTEXT = re.compile(r"muzic|melodi|\bpies[ăae]|\bcânt|playlist|\bbag[ăa]\b|\b(pune|d[ăa])\s*-?\s*(mi|ne)\b", re.I)
_SPELLINGS = [
    (re.compile(r"\b(rege|reghe|regi|reghi|rege[ei]|reggie|regge|raggae)\b", re.I), "reggae"),
    (re.compile(r"\b(lo|low)[ -]?(fi|fai)\b", re.I), "lo-fi"),
    (re.compile(r"\bhip[ -]?hop\b", re.I), "hip-hop"),
    (re.compile(r"\b(r ?n ?b|ar ?en ?bi)\b", re.I), "R&B"),
]


def fix_music_words(text: str) -> str:
    """'bagă-mi niște rege' -> 'bagă-mi niște reggae' (only in a sentence about music)."""
    if not _MUSIC_CONTEXT.search(text):
        return text
    for pat, word in _SPELLINGS:
        text = pat.sub(word, text)
    return text


def hallucinated(text: str, quiet: bool = False) -> bool:
    """True for the phrases Whisper invents on silence, or (on a quiet clip) the hint read back."""
    t = text.lower().strip()
    if t in _HALLUCINATIONS or _HALLUCINATION_RE.search(t):
        return True
    if not quiet:  # a real request can use the hint's own words ("Lerna, ascultă-mă la lecție")
        return False
    # the fixed hint read back on near silence, even with a word skipped or misspelt
    words = re.findall(r"\w+", t)
    hint = set(re.findall(r"\w+", HINT.lower()))
    return len(words) >= 4 and sum(w in hint for w in words) >= 0.6 * len(words)
