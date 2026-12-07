"""Text to speech, streamed. Every provider yields PCM16 mono at 24 kHz (PROTOCOL.md 2).

English inside a Romanian sentence is marked <en>...</en> (the agent writes it that way and
song titles come tagged). Those parts are read by a native English voice, so "Stronger"
sounds English, not like a Romanian word.
"""

from __future__ import annotations

import array
import asyncio
import logging
import re
from typing import AsyncIterator

import edge_tts
import httpx

from .config import ELEVENLABS_KEY, SPEECH_URL

log = logging.getLogger("tts")
RATE = 24000

# id -> (provider, Romanian voice, English voice, label for the voices page)
VOICES: dict[str, tuple[str, str, str, str]] = {
    "alina-en": ("edge", "ro-RO-AlinaNeural", "en-US-AvaMultilingualNeural", "Alina (Microsoft, online, gratuit), engleza citită de Ava"),
    "emil-en": ("edge", "ro-RO-EmilNeural", "en-US-AndrewMultilingualNeural", "Emil (Microsoft, online, gratuit), engleza citită de Andrew"),
    "piper-mihai": ("piper", "speaches-ai/piper-ro_RO-mihai-medium", "en-US-AndrewMultilingualNeural", "Mihai (Piper, local pe PC, cel mai rapid), engleza prin Andrew"),
}
if ELEVENLABS_KEY:
    # Multilingual model: one voice reads Romanian and the English names by itself. First sound ~0.36 s.
    # The free plan allows only the premade voices (library voices need a paid plan) and ~10 000 characters a month.
    VOICES["eleven-sarah"] = ("eleven", "EXAVITQu4vr4xnSDxMaL", "", "Sarah (ElevenLabs, cea mai rapidă, ~10 000 de caractere gratuite pe lună)")
    VOICES["eleven-matilda"] = ("eleven", "XrExE9yKIg1WjnnlVkGX", "", "Matilda (ElevenLabs, la fel de rapidă, aceeași limită)")

DEFAULT_VOICE = "alina-en"

_EN = re.compile(r"<en>(.*?)</en>", re.S | re.I)
_TAG = re.compile(r"</?en>", re.I)


# Sounds with no letters to read: the Romanian voices say "Hm" as "ham". Dropped from what Lerna says.
_FILLER = re.compile(r"(?<![\w-])(h+m+|m+h+m+|m{2,}|u+h*m+|u+h+|ă{2,}|ă+m+|e+h*m+|hm+m*)(?![\w-])[,.!?…]*\s*", re.I)


def drop_fillers(text: str) -> str:
    """'Hm, ce vrei să spui?' -> 'Ce vrei să spui?'"""
    out = _FILLER.sub("", text).strip()
    out = re.sub(r"^[,.;:…\s]+", "", out)
    return out[:1].upper() + out[1:] if out and out[0].islower() and out != text.strip() else out


def plain(text: str) -> str:
    """The text without <en> tags, for subtitles."""
    return _TAG.sub("", text)


_EN_WORDS = set("""the a an you i is are was were what did do does to your my of and in it this that me help please can we let's lets
how have has be will would could should about with for on at from it's i'm you're don't great good nice so tell weekend today
yes no okay ok sure course here there they he she his her our their which when where why who really practice english""".split())
_RO_WORDS = set("""și si să sa de la în in ce e este ai am nu pe cu un o mai care pentru dar sau ca că ca te mă ma îți iti ți ti
bine azi mâine maine hai acum eu tu el ea noi voi lor lui""".split())


def looks_english(text: str) -> bool:
    """A whole sentence the model wrote in English without tagging it."""
    if re.search(r"[ăâîșțşţ]", text, re.I):
        return False
    words = re.findall(r"[a-z']+", text.lower())
    en = sum(w in _EN_WORDS for w in words)
    ro = sum(w in _RO_WORDS for w in words)
    return en >= 2 and en > 2 * ro


# Words of the music world that are English in Romanian speech too.
MUSIC_WORDS = ["reggae", "hip-hop", "hip hop", "lo-fi", "lofi", "rap", "trap", "drill", "rock", "pop", "jazz", "blues", "soul", "funk",
               "R&B", "house", "techno", "EDM", "dubstep", "indie", "metal", "punk", "country", "gospel", "afrobeats", "K-pop",
               "playlist", "remix", "feat", "featuring", "single", "beat", "chill"]


def tag_english(text: str, names: set[str] | list[str]) -> str:
    """Wrap known English names (artists, songs, albums, genres) in <en> wherever they appear outside existing tags."""
    names = sorted({n.strip() for n in names if n and len(n.strip()) > 1 and not re.search(r"[ăâîșțşţ]", n, re.I)}, key=len, reverse=True)
    if not names:
        return text
    pattern = re.compile(r"(?<![\w<])(" + "|".join(re.escape(n) for n in names) + r")(?![\w>])", re.I)
    parts = re.split(r"(<en>.*?</en>)", text, flags=re.S | re.I)
    for i, part in enumerate(parts):
        if not part.lower().startswith("<en>"):
            parts[i] = pattern.sub(lambda m: f"<en>{m.group(1)}</en>", part)
    # neighbouring English parts read as one ("<en>Bob Marley</en> <en>Exodus</en>" stays two, but "</en> <en>" joins)
    return re.sub(r"</en>(\s*[&,]?\s*)<en>", r"\1", "".join(parts))


def segments(text: str) -> list[tuple[str, str]]:
    """[('ro', 'Pun '), ('en', 'Stronger'), ('ro', ' de '), ...] without empty parts."""
    if "<en>" not in text.lower() and looks_english(text):
        return [("en", text.strip())]
    out, pos = [], 0
    for m in _EN.finditer(text):
        if m.start() > pos:
            out.append(("ro", text[pos : m.start()]))
        out.append(("en", m.group(1)))
        pos = m.end()
    out.append(("ro", text[pos:]))
    merged: list[tuple[str, str]] = []
    for lang, part in out:
        if not re.search(r"\w", part):
            if merged:  # keep punctuation with the previous part
                merged[-1] = (merged[-1][0], merged[-1][1] + part)
            continue
        merged.append((lang, part.strip()))
    return merged


async def _pcm_stream(chunks: AsyncIterator[bytes], raw_rate: int = 0) -> AsyncIterator[bytes]:
    """Pipe compressed audio (or raw PCM16 at raw_rate) through ffmpeg as it arrives."""
    src = ["-f", "s16le", "-ar", str(raw_rate), "-ac", "1"] if raw_rate else []
    p = await asyncio.create_subprocess_exec(
        "ffmpeg", "-loglevel", "error", *src, "-i", "pipe:0", "-f", "s16le", "-ac", "1", "-ar", str(RATE), "pipe:1",
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
    )
    assert p.stdin and p.stdout

    async def feed() -> None:
        try:
            async for c in chunks:
                p.stdin.write(c)
                await p.stdin.drain()
        finally:
            p.stdin.close()

    feeder = asyncio.create_task(feed())
    try:
        while True:
            out = await p.stdout.read(4800)
            if not out:
                break
            yield out
        await feeder
    finally:
        if p.returncode is None:
            p.kill()
        feeder.cancel()


async def _edge_chunks(text: str, voice: str, rate: str) -> AsyncIterator[bytes]:
    # The free Edge service now and then answers "No audio was received": one retry fixes it.
    for attempt in range(2):
        got = False
        try:
            async for chunk in edge_tts.Communicate(text, voice, rate=rate).stream():
                if chunk["type"] == "audio":
                    got = True
                    yield chunk["data"]
            return
        except edge_tts.exceptions.NoAudioReceived:
            if got or attempt:
                raise
            log.warning("edge gave no audio for %r, retrying", text[:30])


async def _piper_chunks(text: str, voice: str) -> AsyncIterator[bytes]:
    # The streamed WAV header holds only the first chunk's length, so take raw PCM (22 050 Hz).
    async with httpx.AsyncClient(timeout=30) as c:
        async with c.stream("POST", f"{SPEECH_URL}/v1/audio/speech",
                            json={"model": voice, "voice": voice.split("-")[-2], "input": text, "response_format": "pcm"}) as r:
            r.raise_for_status()
            async for b in r.aiter_bytes():
                yield b


_ELEVEN_SLOTS = asyncio.Semaphore(2)  # the free plan allows 2 requests at a time (429 beyond)


async def _eleven_chunks(text: str, voice: str, lang: str = "ro") -> AsyncIterator[bytes]:
    async with _ELEVEN_SLOTS, httpx.AsyncClient(timeout=30) as c:
        async with c.stream("POST", f"https://api.elevenlabs.io/v1/text-to-speech/{voice}/stream?output_format=pcm_24000",
                            headers={"xi-api-key": ELEVENLABS_KEY},
                            json={"text": text, "model_id": "eleven_flash_v2_5", "language_code": lang}) as r:
            r.raise_for_status()
            async for b in r.aiter_bytes():
                yield b


def _source(lang: str, part: str, provider: str, ro_voice: str, en_voice: str, rate: str) -> tuple[AsyncIterator[bytes], int]:
    if provider == "eleven":  # same voice, told which language it is reading
        return _eleven_raw(part, ro_voice, lang), 24000
    if lang == "en":
        return _edge_chunks(part, en_voice, rate), 0
    if provider == "edge":
        return _edge_chunks(part, ro_voice, rate), 0
    return _piper_chunks(part, ro_voice), 22050


_PIPER_RO = "speaches-ai/piper-ro_RO-mihai-medium"


async def _with_fallback(lang: str, part: str, provider: str, ro_voice: str, en_voice: str, rate: str) -> AsyncIterator[bytes]:
    """The chosen voice; if it gives no sound at all (Edge 'No audio was received'), the local Piper voice on the PC
    reads the sentence instead, so Lerna is never silent in front of the jury."""
    got = False
    try:
        async for pcm in _pcm_stream(*_source(lang, part, provider, ro_voice, en_voice, rate)):
            got = True
            yield pcm
    except Exception as e:  # noqa: BLE001
        if got:
            raise
        log.warning("tts %s gave nothing for %r (%s): Piper reads it", provider, part[:30], e)
    if not got and provider != "piper":
        async for pcm in _pcm_stream(_piper_chunks(part, _PIPER_RO), 22050):
            yield pcm


def _trim(pcm: bytes, threshold: int = 350, keep_ms: int = 25) -> bytes:
    """Cut the silence the voice puts before and after a fragment, so 'Pun' + 'Stronger' join smoothly."""
    a = array.array("h")
    a.frombytes(pcm[: len(pcm) // 2 * 2])
    first = next((i for i, v in enumerate(a) if abs(v) > threshold), 0)
    last = next((i for i in range(len(a) - 1, -1, -1) if abs(a[i]) > threshold), len(a) - 1)
    keep = RATE * keep_ms // 1000
    return a[max(0, first - keep) : min(len(a), last + keep)].tobytes()


async def _eleven_raw(text: str, voice: str, lang: str) -> AsyncIterator[bytes]:
    async for b in _eleven_chunks(text, voice, lang):
        yield b


async def stream(text: str, voice_id: str = DEFAULT_VOICE, rate: str = "+5%") -> AsyncIterator[bytes]:
    """PCM16 24 kHz chunks for `text` as soon as they exist. Errors are logged, not raised.

    One language: streamed as the voice produces it. Romanian mixed with <en> parts: all parts
    are made at the same time, trimmed and joined, then sent.
    """
    provider, ro_voice, en_voice, _ = VOICES.get(voice_id, VOICES[DEFAULT_VOICE])
    parts = segments(text)
    if len(parts) == 1:
        lang, part = parts[0]
        try:
            async for pcm in _with_fallback(lang, part, provider, ro_voice, en_voice, rate):
                yield pcm
        except Exception as e:  # noqa: BLE001 - a voice failure must not kill the turn
            log.error("tts %s %r failed: %s", voice_id, part[:40], e)
        return

    async def whole(lang: str, part: str) -> bytes:
        out = bytearray()
        try:
            async for pcm in _with_fallback(lang, part, provider, ro_voice, en_voice, rate):
                out += pcm
        except Exception as e:  # noqa: BLE001
            log.error("tts %s %r failed: %s", voice_id, part[:40], e)
        return _trim(bytes(out))

    # The first part plays as soon as it starts arriving; the others are made meanwhile.
    gap = b"\x00\x00" * (RATE * 60 // 1000)
    later = [asyncio.create_task(whole(lang, part)) for lang, part in parts[1:]]
    try:
        first = await whole(*parts[0])
        yield first + gap
        for i, task in enumerate(later):
            yield await task + (gap if i < len(later) - 1 else b"")
    finally:
        for task in later:
            task.cancel()


async def synthesize(text: str, voice_id: str = DEFAULT_VOICE) -> bytes:
    """The whole utterance at once (voices page)."""
    out = bytearray()
    async for b in stream(text, voice_id):
        out += b
    return bytes(out)
