"""One connected terminal: its screen, its voice output, music queue, timer and quiz state."""

from __future__ import annotations

import asyncio
import warnings

with warnings.catch_warnings():
    warnings.simplefilter("ignore", DeprecationWarning)
    import audioop  # 8-bit 16 kHz voice for the ESP32 (Python 3.12 still has it)
from datetime import date, datetime, timedelta
import logging
import re
import time
from dataclasses import dataclass, field
from typing import Any

from fastapi import WebSocket

from . import mathfmt, db, tts
from . import music
from .music import Track

log = logging.getLogger("session")

STICKY = {"card", "timer", "music", "list", "calendar"}
_MIRROR_ONLY = {"screen", "subtitle", "audio_begin", "audio_end", "audio_stop", "music"}


@dataclass
class Quiz:
    lesson_id: int
    title: str
    questions: list[dict[str, Any]]
    terms: list[str] = field(default_factory=list)
    index: int = 0
    result: dict[str, Any] | None = None  # the verdict card, shown until the student asks for the next question
    score: dict[str, int] = field(default_factory=lambda: {"corect": 0, "partial": 0, "gresit": 0})


@dataclass
class _Speech:
    text: str  # what the screen shows (formulas as symbols)
    chunks: asyncio.Queue
    producer: asyncio.Task
    cancelled: bool = False


class Session:
    """State and output helpers for one device on /ws/device."""

    def __init__(self, ws: WebSocket) -> None:
        self.ws = ws
        self.device = "sim"
        self.audio_fmt = ""  # "u8_16k": the ESP32 wants 8-bit 16 kHz voice (3x less Wi-Fi than PCM16 24 kHz)
        self.history: list[dict[str, Any]] = []
        self.quiz: Quiz | None = None
        self.queue: list[Track] = []
        self.qpos = 0
        self.music_on = False
        self.music_screen: dict[str, Any] | None = None
        self.music_errors = 0
        self.last_heard = ""  # the student's last words, for checks the model can't be trusted with
        self.known_names: set[str] = set(tts.MUSIC_WORDS)  # grows with every artist, song and album played
        self.timer: asyncio.Task | None = None
        self.ringing: dict[str, Any] | None = None  # the alarm going off right now
        self.cal_day: date | None = None  # the day picked on the calendar screen
        self.reminding = False  # a reminder card waits for a button
        self._alarm_task: asyncio.Task | None = None
        self.screen: dict[str, Any] = {"view": "face", "mood": "happy"}
        self.sticky = False  # a card/timer/music/list was set during this turn
        self.explain: dict[str, Any] | None = None  # explanation card filled sentence by sentence while it is spoken
        self.played: list[str] = []  # sentences spoken in this turn
        # Items: a sentence to play, or a bare Future (a marker to resolve).
        self._speech: asyncio.Queue[_Speech | asyncio.Future] = asyncio.Queue()
        self._speaker = asyncio.create_task(self._speak_loop())
        self._audio_id = 0
        self._play_until = 0.0  # when the ESP32 finishes what it was sent (for pacing)
        self._current: _Speech | None = None
        self.last_active = time.monotonic()
        # Demo: Chrome de pe laptop lipit de sesiunea terminalului. Ecranele merg la amandoi;
        # vocea si muzica doar la laptop (boxele lui), terminalul primeste doar inceputul/sfarsitul vocii.
        self.mirror: WebSocket | None = None
        self.wants_mirror = False  # un Chrome singur, care s-ar lipi de terminal cand apare

    # Output

    async def send(self, msg: dict[str, Any]) -> None:
        mirror = self.mirror
        # Cu oglinda: ecranele, vocea si muzica merg doar la Chrome; Chrome trimite terminalului fiecare ecran
        # exact cand il arata (mesajul "show"), ca sa fie sincronizate la propozitie.
        to_device = not (mirror and msg.get("t") in _MIRROR_ONLY)
        if to_device:
            try:
                await self.ws.send_json(msg)
            except Exception:  # noqa: BLE001 - the socket may already be gone
                pass
        if mirror:
            try:
                await mirror.send_json(msg)
            except Exception:  # noqa: BLE001
                if self.mirror is mirror:
                    self.mirror = None

    async def show(self, view: str, *, with_voice: bool = False, **fields: Any) -> None:
        """with_voice: the terminal shows it when the next sentence starts playing, not when it arrives."""
        for k in ("text", "body", "title", "question"):  # cards from lessons and the model can hold formulas too
            if isinstance(fields.get(k), str):
                fields[k] = mathfmt.for_screen(fields[k])
        self.screen = {"view": view, **fields}
        if view in STICKY:
            self.sticky = True
        await self.send({"t": "screen", **self.screen, **({"with_voice": True} if with_voice else {})})

    @property
    def voice(self) -> str:
        return db.setting("voice", tts.DEFAULT_VOICE)

    def say(self, text: str) -> None:
        """Queue a sentence: synthesis starts now and streams, playback keeps the order."""
        text = tts.drop_fillers(text.strip())
        if not text:
            return
        # formulas: symbols on the screen, words for the voice ("logaritm în baza a din b")
        shown, spoken = mathfmt.for_screen(text), mathfmt.for_speech(text)
        spoken = tts.tag_english(spoken, self.known_names)  # artists, songs, albums, genres: English pronunciation
        log.debug("say: %s", spoken)
        chunks: asyncio.Queue[bytes | None] = asyncio.Queue()
        producer = asyncio.create_task(self._synth(spoken, chunks))
        self._speech.put_nowait(_Speech(shown, chunks, producer))

    async def _synth(self, text: str, chunks: asyncio.Queue[bytes | None]) -> None:
        try:
            async for pcm in tts.stream(text, self.voice):
                chunks.put_nowait(pcm)
        finally:
            chunks.put_nowait(None)

    async def speech_done(self) -> None:
        """Wait until everything queued so far has been sent."""
        done = asyncio.get_running_loop().create_future()
        self._speech.put_nowait(done)
        await done

    async def stop_speaking(self) -> None:
        if self._current:
            self._current.producer.cancel()
            self._current.cancelled = True
        while not self._speech.empty():
            item = self._speech.get_nowait()
            if isinstance(item, _Speech):
                item.producer.cancel()
            elif not item.done():
                item.set_result(None)
        await self.send({"t": "audio_stop"})

    async def _speak_loop(self) -> None:
        while True:
            item = await self._speech.get()
            if not isinstance(item, _Speech):
                if not item.done():
                    item.set_result(None)
                continue
            self._current = item
            full = tts.plain(item.text)
            self.played.append(full)
            text = full[:140]
            if self.explain is not None:
                self.explain["body"] = f"{self.explain['body']} {full}".strip()
                await self.show("card", with_voice=True, **self.explain)
            elif self.sticky:
                await self.send({"t": "subtitle", "text": text})
            else:
                await self.show("talk", with_voice=True, text=text)
            self._audio_id += 1
            aid, sent = self._audio_id, 0
            rc_state = None  # resampler state for this sentence (u8_16k)
            await self.send({"t": "audio_begin", "id": aid, "rate": tts.RATE, "channels": 1, "format": "pcm16"})
            while not item.cancelled:
                pcm = await item.chunks.get()
                if pcm is None:
                    break
                try:
                    if self.mirror:  # vocea pe boxele laptopului; terminalul doar tine textul cat dureaza
                        try:
                            await self.mirror.send_bytes(pcm)
                        except Exception:  # noqa: BLE001
                            self.mirror = None
                    elif getattr(self, "device", "") == "esp32":
                        # the ESP32 has ~0.25 s of buffer: send in 0.1 s pieces, at most 0.2 s ahead of what it plays
                        step = tts.RATE // 10 * 2
                        for i in range(0, len(pcm), step):
                            piece = pcm[i:i + step]
                            now = time.monotonic()
                            ahead = self._play_until - now
                            if ahead > 0.2:
                                await asyncio.sleep(ahead - 0.2)
                                if item.cancelled:
                                    break
                                now = time.monotonic()
                            out = piece
                            if self.audio_fmt == "u8_16k":
                                out, rc_state = audioop.ratecv(piece, 2, 1, tts.RATE, 16000, rc_state)
                                out = audioop.bias(audioop.lin2lin(out, 2, 1), 1, 128)
                            await self.ws.send_bytes(out)
                            self._play_until = max(self._play_until, now) + len(piece) / 2 / tts.RATE
                    else:
                        await self.ws.send_bytes(pcm)
                except Exception:  # noqa: BLE001 - socket gone
                    return
                sent += len(pcm)
            self._current = None
            log.info("voice %d: %.2f s, %s", aid, sent / 2 / tts.RATE, full[:50])
            await self.send({"t": "audio_end", "id": aid, "seconds": round(sent / 2 / tts.RATE, 2)})

    def start_explain(self, title: str, footer: str) -> None:
        """From now on, what Lerna says also goes on an explanation card (starting with what was already said)."""
        if self.explain is None:
            self.explain = {"kind": "explain", "title": title, "body": " ".join(self.played), "footer": footer}

    # Music

    async def play_current(self) -> None:
        """Play the current track in full (streamed through the server), or its 30 s preview if that failed."""
        if not self.queue:
            return
        t = self.queue[self.qpos % len(self.queue)]
        self.music_on = True
        full = not t.failed
        if full:
            music.prefetch(t)
        if len(self.queue) > 1:  # the next song downloads while this one plays
            music.prefetch(self.queue[(self.qpos + 1) % len(self.queue)])
        await self.send({"t": "music", "action": "play", **t.dict(), "url": music.stream_url(t) if full else t.url})
        await self.show("music", title=music.speakable(t.title), artist=t.artist, album=t.album, cover=t.cover,
                        source="YouTube" if full else "Deezer, 30 s", duration=t.duration if full else 30)
        self.music_screen = dict(self.screen)

    async def music_failed(self) -> None:
        """The terminal could not play the current track: preview first, then the next song, never a run of skips."""
        if not self.queue or not self.music_on:
            return
        t = self.queue[self.qpos % len(self.queue)]
        t.failed += 1
        self.music_errors += 1
        if self.music_errors >= 3:
            log.error("music: 3 failures in a row, stopping")
            await self.music("stop")
            self.say("Nu reușesc să pornesc muzica acum. Mai încearcă puțin mai târziu.")
            return
        if t.failed == 1:
            await self.play_current()  # same song, 30 s preview
        else:
            await self.music("next")

    async def music(self, action: str) -> None:
        if action == "next" and self.queue:
            self.qpos = (self.qpos + 1) % len(self.queue)
            await self.play_current()
        elif action == "prev" and self.queue:
            self.qpos = (self.qpos - 1) % len(self.queue)
            await self.play_current()
        elif action in ("pause", "resume", "stop"):
            self.music_on = action == "resume"
            await self.send({"t": "music", "action": action})
            if action == "stop":
                self.music_screen = None
                self.sticky = False
                await self.show("face", mood="happy")

    # Timer

    def start_timer(self, minutes: float, label: str) -> None:
        if self.timer:
            self.timer.cancel()
        self.timer = asyncio.create_task(self._timer(minutes, label))

    async def _timer(self, minutes: float, label: str) -> None:
        await asyncio.sleep(minutes * 60)
        self.timer = None
        self.sticky = False
        from .agent import duration

        # rings like the alarm until a button is pressed: he may be in the other room
        pause = " Bravo! Ia o pauză de cinci minute." if minutes >= 10 else ""
        what = "" if re.search(r"\d|secund|minut|timer|cronometr", label, re.I) else f", {label}"
        await self.ring({"kind": "timer", "label": label if what else duration(minutes),
                         "line": f"Gata, au trecut {duration(minutes)}{what}.{pause}"})

    # Alarm

    async def status(self) -> None:
        """What the idle clock shows besides the time: the next alarm and what is on today."""
        from .agent import day_items, next_alarm

        today = [i for i in day_items(date.today()) if not i["done"] and i["kind"] != "alarm"]
        line = " · ".join(i["say"] for i in today[:2]) + (f" · +{len(today) - 2}" if len(today) > 2 else "")
        await self.send({"t": "status", "next_alarm": next_alarm(), "today": line})

    async def show_calendar(self, day: date, with_voice: bool = False) -> None:
        """The month around `day`: today ringed, a dot per kind of thing on each day, that day's list beside it."""
        from .agent import MONTHS, WEEKDAYS, day_items

        self.cal_day = day
        first = day.replace(day=1)
        nxt = (first + timedelta(days=32)).replace(day=1)
        marks: dict[str, list[str]] = {}
        for p in db.rows("SELECT due, kind FROM planner WHERE done = 0 AND due >= ? AND due < ?", (first.isoformat(), nxt.isoformat())):
            marks.setdefault(str(int(p["due"][8:10])), []).append(p["kind"])
        for a in db.rows("SELECT at, kind FROM alarms WHERE done = 0 AND at >= ? AND at < ?", (first.isoformat(), nxt.isoformat())):
            if a["kind"] == "reminder":
                marks.setdefault(str(int(a["at"][8:10])), []).append("reminder")
        items = day_items(day)
        await self.show("calendar", with_voice=with_voice, year=day.year, month=day.month, month_name=MONTHS[day.month - 1],
                        first_weekday=first.weekday(), days=(nxt - first).days, selected=day.day,
                        today=date.today().isoformat(), marks={k: sorted(set(v)) for k, v in marks.items()},
                        day_title=f"{WEEKDAYS[day.weekday()].capitalize()} {day.day} {MONTHS[day.month - 1]}",
                        items=[{"kind": i["kind"], "text": i["text"], "sub": i["sub"], "done": i["done"]} for i in items[:5]],
                        footer="◀ ▶ zi · ▲ ▼ săptămână · B închide")

    async def remind(self, reminder: dict[str, Any]) -> None:
        """A reminder at its time: a chime, the card, the sentence; the card stays until a button."""
        at = datetime.fromisoformat(reminder["at"])
        await self.stop_speaking()
        await self.send({"t": "sound", "id": "alert"})
        self.reminding = True
        await self.show("card", kind="reminder", title=f"Reminder · {at.hour}:{at.minute:02d}", body=reminder["label"],
                        footer="apasă orice buton")
        self.say(f"Îți amintesc: {reminder['label']}.")

    async def ring(self, alarm: dict[str, Any]) -> None:
        """The alarm (or a finished timer) goes off: ringing and a big time on screen until a button (▶ = 9 more minutes)."""
        self.ringing = alarm
        await self.stop_speaking()
        if self.music_on:
            await self.send({"t": "music", "action": "pause"})
        if alarm.get("kind") == "timer":
            await self.show("alarm", time="00:00", label=f"Timer · {alarm['label']}", footer="apasă orice buton")
        else:
            at = datetime.fromisoformat(alarm["at"])
            await self.show("alarm", time=f"{at.hour}:{at.minute:02d}", label=alarm.get("label") or "",
                            footer="A sau B oprește · ▶ încă 9 minute")
        await self.send({"t": "alarm", "action": "start"})
        self._alarm_task = asyncio.create_task(self._alarm_timeout(alarm))

    async def _alarm_timeout(self, alarm: dict[str, Any]) -> None:
        await asyncio.sleep(600)  # nobody came in 10 minutes: quiet again
        if self.ringing is alarm:
            await self.stop_alarm(quiet=True)

    async def say_alone(self, text: str, mood: str = "happy") -> None:
        """Something said outside a conversation (timer done, alarm stopped): the face comes back after it."""
        self.say(text)
        await self.speech_done()
        if self._current is None and self._speech.empty() and not self.ringing:
            await self.show("face", mood=mood)

    async def stop_alarm(self, snooze: bool = False, quiet: bool = False) -> None:
        alarm, self.ringing = self.ringing, None
        if not alarm:
            return
        if self._alarm_task and self._alarm_task is not asyncio.current_task():
            self._alarm_task.cancel()
        await self.send({"t": "alarm", "action": "stop"})
        self.sticky = False
        if alarm.get("kind") == "timer":
            await self.show("face", mood="proud")
            if not quiet:
                asyncio.create_task(self.say_alone(alarm["line"], mood="proud"))
        elif snooze:
            at = (datetime.now() + timedelta(minutes=9)).isoformat(timespec="minutes")
            db.execute("INSERT INTO alarms (at, label) VALUES (?,?)", (at, alarm.get("label") or ""))
            await self.show("face", mood="sleepy")
            asyncio.create_task(self.say_alone("Bine, încă nouă minute.", mood="sleepy"))
        elif not quiet:
            now = datetime.now()
            hello = "Bună dimineața!" if now.hour < 12 else "Gata, am oprit alarma."
            today = [p for p in db.planner_list() if p["due"] == now.date().isoformat()]
            plan = ""
            if today:
                first = today[0]
                kind = {"test": "test", "tema": "temă"}.get(first["kind"], "ceva")
                plan = f" Azi ai {kind} la {first['subject']}" + (f" și încă {len(today) - 1} lucruri." if len(today) > 1 else ".")
            await self.show("face", mood="happy")
            from .agent import duration

            line = f"{hello} E ora {now.hour} și {duration(now.minute)}.{plan}" if now.minute else f"{hello} E ora {now.hour} fix.{plan}"
            asyncio.create_task(self.say_alone(line))
        else:
            await self.show("face", mood="calm")
        await self.status()

    async def close(self) -> None:
        self._speaker.cancel()
        if self.timer:
            self.timer.cancel()


SESSIONS: set[Session] = set()
