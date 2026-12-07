"""Music sources behind one interface. Deezer needs no account (30 s previews)."""

from __future__ import annotations

import asyncio
import logging
import random
import re
import sys
import time
import uuid
from typing import AsyncIterator
from dataclasses import asdict, dataclass, field

import httpx

log = logging.getLogger("music")
API = "https://api.deezer.com"


@dataclass
class Track:
    title: str
    artist: str
    url: str
    cover: str
    source: str
    duration: int = 0
    album: str = ""
    failed: int = field(default=0, repr=False)  # 1 = the full song failed, play the preview
    token: str = field(default="", repr=False)  # the server stream of the whole song

    def dict(self) -> dict:
        d = asdict(self)
        d.pop("failed")
        d.pop("token")
        return d


def _track(i: dict) -> Track | None:
    if not i.get("preview"):
        return None
    album = i.get("album") or {}
    return Track(i.get("title_short") or i["title"], i["artist"]["name"], i["preview"], album.get("cover_big") or album.get("cover_medium", ""),
                 "Deezer", int(i.get("duration") or 0), album=album.get("title", ""))


async def _get(c: httpx.AsyncClient, path: str, **params) -> list[dict]:
    try:
        r = await c.get(f"{API}{path}", params=params)
        r.raise_for_status()
        return r.json().get("data", [])
    except httpx.HTTPError as e:
        log.error("deezer %s %s failed: %s", path, params, e)
        return []


def speakable(name: str) -> str:
    """How a title is said: 'Three Little Birds/Three Little Birds (Dub)' -> 'Three Little Birds',
    'Stronger (Remastered 2007)' -> 'Stronger', 'X - Live at Y' -> 'X'."""
    name = re.split(r"\s*/\s*|\s+-\s+", name)[0]
    name = re.sub(r"\s*[\(\[][^\)\]]*[\)\]]", "", name)
    name = re.sub(r"\s+(feat\.?|ft\.?)\s.*$", "", name, flags=re.I)
    return name.strip().rstrip(".!?") or name  # 'HUMBLE.' / 'DAMN.' would end the spoken sentence twice


def _main_artist(name: str) -> str:
    """'Bob Marley & The Wailers' -> 'bob marley' (so a query for Bob Marley finds him, not a song called 'Bob Marley')."""
    return re.split(r"\s+(?:&|and|feat\.?|ft\.?|x|with)\s+|,", name.lower())[0].strip()


async def search(c: httpx.AsyncClient, query: str) -> list[Track]:
    """Tracks for one query, by the artist the query names when there is one.

    "Kanye West Stronger" first tries the track by Kanye West (not a string-quartet cover);
    "Kanye West" alone gives the artist's top tracks.
    """
    q = query.lower()
    hits = [t for t in (_track(i) for i in await _get(c, "/search", q=query, limit=25)) if t]
    by_named_artist = [t for t in hits if _main_artist(t.artist) in q]
    if by_named_artist:
        exact = [t for t in by_named_artist if t.title.lower() in q]
        return exact[:1] + [t for t in by_named_artist if t not in exact]
    artists = await _get(c, "/search/artist", q=query, limit=1)
    if artists and _main_artist(artists[0]["name"]) in q:
        top = await _get(c, f"/artist/{artists[0]['id']}/top", limit=10)
        return [t for t in (_track(i) for i in top) if t]
    return hits[:5]


async def build_queue(queries: list[str], per_query: int = 3) -> list[Track]:
    """A few tracks for each search, the first query's best match first, no duplicates."""
    async with httpx.AsyncClient(timeout=10) as c:
        results = await asyncio.gather(*(search(c, q) for q in queries[:6]))
    seen: set[str] = set()
    queue: list[Track] = []
    for i, found in enumerate(results):
        pick = found[:1] + random.sample(found[1:], min(len(found) - 1, per_query - 1)) if i == 0 else random.sample(found, min(len(found), per_query))
        for t in pick:
            key = f"{t.artist}|{t.title}".lower()
            if key not in seen:
                seen.add(key)
                queue.append(t)
    if len(queue) > 2:
        rest = queue[1:]
        random.shuffle(rest)
        queue = [queue[0], *rest]
    return queue


# Full songs. YouTube refuses its audio URLs to anything but yt-dlp itself (403 since 28 Oct 2026),
# so the server streams the song: yt-dlp downloads it while ffmpeg turns it into MP3 for the terminal.
# One process pair per song; it stops as soon as the terminal stops listening.

STREAMS: dict[str, str] = {}  # token -> yt-dlp search
_YT = [sys.executable, "-m", "yt_dlp", "--js-runtimes", "node", "--remote-components", "ejs:github",
       "-f", "bestaudio[ext=m4a]/bestaudio", "--no-playlist", "--match-filter", "duration < 900", "-q", "-o", "-"]


@dataclass
class _Feed:
    """A song being downloaded into memory; any number of listeners read it while it grows."""
    buf: bytearray = field(default_factory=bytearray)
    done: bool = False
    grew: asyncio.Condition = field(default_factory=asyncio.Condition)
    task: asyncio.Task | None = None


_FEEDS: dict[str, _Feed] = {}


def stream_url(t: Track) -> str:
    """The server URL of the whole song (one token per track, so a prefetched song is reused)."""
    if not t.token:
        t.token = uuid.uuid4().hex[:16]
        STREAMS[t.token] = f"ytsearch1:{t.artist} {t.title} official audio"
        if len(STREAMS) > 300:
            STREAMS.pop(next(iter(STREAMS)))
    return f"/api/music/stream/{t.token}.mp3"


def prefetch(t: Track) -> None:
    """Start downloading a song now (~10 s before its first note), so it plays at once when asked for."""
    stream_url(t)
    if t.token in _FEEDS:
        return
    feed = _FEEDS[t.token] = _Feed()
    feed.task = asyncio.create_task(_produce(t.token, feed))
    while len(_FEEDS) > 4:  # keep memory small: the current song and the next ones
        old = _FEEDS.pop(next(iter(_FEEDS)))
        if old.task:
            old.task.cancel()


async def _produce(token: str, feed: _Feed) -> None:
    """YouTube sometimes gives nothing on the first try (its JS challenge): one retry before giving up."""
    try:
        for attempt in range(2):
            await _produce_once(token, feed)
            if feed.buf:
                break
            log.warning("song %r: no audio (try %d)", STREAMS.get(token), attempt + 1)
    finally:
        async with feed.grew:
            feed.done = True
            feed.grew.notify_all()


async def _produce_once(token: str, feed: _Feed) -> None:
    query = STREAMS[token]
    t0 = time.monotonic()
    yt = await asyncio.create_subprocess_exec(*_YT, query, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    ff = await asyncio.create_subprocess_exec(
        "ffmpeg", "-loglevel", "error", "-i", "pipe:0", "-vn", "-ac", "2", "-b:a", "160k", "-f", "mp3", "pipe:1",
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
    )
    assert yt.stdout and ff.stdin and ff.stdout

    async def pump() -> None:
        try:
            while chunk := await yt.stdout.read(65536):
                ff.stdin.write(chunk)
                await ff.stdin.drain()
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            ff.stdin.close()

    feeder = asyncio.create_task(pump())
    try:
        while chunk := await ff.stdout.read(32768):
            if not feed.buf:
                log.info("song %r: first audio after %.1fs", query, time.monotonic() - t0)
            async with feed.grew:
                feed.buf += chunk
                feed.grew.notify_all()
    finally:
        feeder.cancel()
        for p in (yt, ff):
            if p.returncode is None:
                p.kill()


async def stream_mp3(token: str) -> AsyncIterator[bytes]:
    """MP3 bytes of the song behind `token`, from the start, as fast as they exist."""
    track = Track("", "", "", "", "", token=token)
    prefetch(track)
    feed = _FEEDS[token]
    pos = 0
    while True:
        async with feed.grew:
            while pos >= len(feed.buf) and not feed.done:
                await feed.grew.wait()
            chunk = bytes(feed.buf[pos:])
            finished = feed.done
        if chunk:
            pos += len(chunk)
            yield chunk
        elif finished:
            return
