"""HTTP API for the phone app and the WebSocket for the terminal (docs/PROTOCOL.md)."""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta
import io
import json
import logging
import time
import wave

from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI, File, HTTPException, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, Response, StreamingResponse
from pydantic import BaseModel

from . import agent, db, lessons, music, stt, tts
from .config import ASSISTANT_NAME, DATA, UPLOADS
from .session import SESSIONS, Session

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", datefmt="%H:%M:%S")
log = logging.getLogger("main")
RECORDINGS = DATA / "recordings"

app = FastAPI(title="HSIC terminal")
# the public simulator and app (Vercel) call this server through a tunnel
app.add_middleware(CORSMiddleware, allow_origin_regex=r"https://lerna-[a-z0-9-]+\.vercel\.app|http://localhost:\d+",
                   allow_methods=["*"], allow_headers=["*"])
db.init()


@app.on_event("startup")
async def _warm() -> None:
    import types

    from .llm import warm

    asyncio.create_task(warm(agent.system_prompt(types.SimpleNamespace(quiz=None)), agent.TOOLS))
    asyncio.create_task(stt.transcribe(b"\x01\x00" * 16000, gate=False))  # loads Whisper on the PC (~10 s the first time)
    asyncio.create_task(_alarm_loop())


async def _alarm_loop() -> None:
    """Rings every connected terminal when an alarm is due; a minute tick keeps the idle clock's 'next alarm' fresh."""
    last_minute = ""
    while True:
        await asyncio.sleep(1)
        try:
            now = datetime.now()
            minute = now.isoformat(timespec="minutes")
            for alarm in db.rows("SELECT id, at, label, kind FROM alarms WHERE done = 0 AND at <= ?", (minute,)):
                late = (now - datetime.fromisoformat(alarm["at"])).total_seconds()
                if SESSIONS or late > 3600:  # no terminal on: it rings when one connects, up to an hour late
                    db.execute("UPDATE alarms SET done = 1 WHERE id = ?", (alarm["id"],))
                    for s in list(SESSIONS):
                        await (s.remind(alarm) if alarm["kind"] == "reminder" else s.ring(alarm))
            if minute != last_minute:
                last_minute = minute
                for s in list(SESSIONS):
                    await s.status()
        except Exception:  # noqa: BLE001 - the loop must survive anything
            log.exception("alarm loop")


# Terminal

@app.websocket("/ws/device")
async def device(ws: WebSocket) -> None:
    await ws.accept()
    s = Session(ws)
    SESSIONS.add(s)
    audio = bytearray()
    mirroring = False
    recording = False
    live: stt.Live | None = None
    turn_task: asyncio.Task | None = None
    await s.show("face", mood="happy")
    await s.status()
    try:
        while True:
            msg = await ws.receive()
            if msg["type"] == "websocket.disconnect":
                log.info("device closed the socket, code %s", msg.get("code"))
                break
            if msg.get("bytes") is not None:
                if recording:
                    audio += msg["bytes"]
                    if live:
                        live.push(msg["bytes"])
                continue
            data = json.loads(msg.get("text") or "{}")
            t = data.get("t")
            if t == "hello":
                s.device = data.get("device", "sim")
                s.audio_fmt = data.get("audio", "")
                log.info("device connected: %s", s.device)
                host = next((x for x in SESSIONS if x.device == "esp32" and x is not s), None)
                if s.device == "sim" and data.get("mirror") and host:
                    # Chrome devine oglinda terminalului: de acum totul de pe socketul asta merge in sesiunea lui
                    SESSIONS.discard(s)
                    await s.close()
                    s, mirroring = host, True
                    old_mirror, s.mirror = s.mirror, ws
                    if old_mirror:  # alt tab era oglinda: ala se opreste (4001 = nu te mai reconecta)
                        await _drop(old_mirror, 4001)
                    log.info("sim is now the mirror of the terminal (its mic and speakers)")
                    await s.ws.send_json({"t": "mirror", "on": True})
                    await ws.send_json({"t": "screen", **s.screen})
                    await s.status()
                    continue
                if s.device == "sim":
                    s.wants_mirror = bool(data.get("mirror"))
                if s.device == "esp32":
                    # E un singur terminal: o sesiune esp32 mai veche e o fantoma (placa a fost resetata sau a
                    # ramas fara curent si n-a apucat sa inchida socketul). Chrome se lipea de ea si vorbea in gol.
                    for x in [x for x in SESSIONS if x is not s and x.device == "esp32"]:
                        log.warning("dropping a stale terminal session")
                        _keep(x)
                        x.device = "esp32-old"   # finally-ul ei nu mai suprascrie starea pastrata
                        SESSIONS.discard(x)
                        if x.mirror:
                            await _drop(x.mirror)
                            x.mirror = None
                        await _drop(x.ws)
                _restore(s)
                if s.device == "esp32":  # un Chrome deja deschis se reconecteaza si se lipeste de terminal
                    for x in list(SESSIONS):
                        if x is not s and x.device == "sim" and x.wants_mirror:
                            await _drop(x.ws)
            elif t == "ptt" and data.get("state") == "down":
                await _stop_alarm(s, quiet=True)
                await s.stop_speaking()
                if turn_task and not turn_task.done():
                    turn_task.cancel()
                if s.music_on:
                    await s.send({"t": "music", "action": "duck"})
                audio.clear()
                if live:
                    live.cancel()
                live = stt.Live()  # streams to the transcriber while he speaks
                recording = True
                await s.show("listen")
            elif t == "ptt" and data.get("state") == "up":
                recording = False
                pcm = bytes(audio)
                turn_task = asyncio.create_task(_heard(s, pcm, live))
                live = None
            elif t in ("show", "lvl", "mpos"):
                if mirroring and s.mirror is ws:  # ce arata Chrome acum, pe terminal
                    try:
                        if t == "show" and isinstance(data.get("screen"), dict) and data["screen"].get("view") not in (None, "boot"):
                            log.info("mirror show %.2f %s %s", time.time(), data["screen"].get("view"), str(data["screen"].get("text") or data["screen"].get("title") or "")[:40])
                            await s.ws.send_json({"t": "screen", **{k: v for k, v in data["screen"].items() if k not in ("t", "with_voice")}})
                        elif t == "show" and "subtitle" in data:
                            await s.ws.send_json({"t": "subtitle", "text": data.get("subtitle") or ""})
                        elif t != "show":
                            await s.ws.send_json(data)
                    except Exception:  # noqa: BLE001 - terminalul tocmai a plecat
                        pass
            elif t == "text" and data.get("text", "").strip():
                await s.stop_speaking()
                turn_task = asyncio.create_task(agent.turn(s, data["text"].strip()))
            elif t == "btn":
                await _button(s, data.get("id", ""))
            elif t == "music_state" and data.get("state") == "playing":
                s.music_errors = 0
            elif t == "music_state" and data.get("state") == "ended":
                await s.music("next")
            elif t == "music_state" and data.get("state") == "error":
                await s.music_failed()
    except WebSocketDisconnect as e:
        log.info("device closed the socket, code %s", e.code)
    except Exception as e:  # noqa: BLE001
        log.warning("device socket error: %r", e)
    finally:
        if mirroring:
            if s.mirror is ws:
                s.mirror = None
                try:
                    await s.ws.send_json({"t": "mirror", "on": False})
                    await s.ws.send_json({"t": "screen", **s.screen})
                except Exception:  # noqa: BLE001
                    pass
            log.info("mirror disconnected")
        else:
            SESSIONS.discard(s)
            _keep(s)
            await s.close()
            if s.mirror:  # terminalul a plecat: Chrome se reconecteaza si merge singur (sau se lipeste iar cand revine)
                await _drop(s.mirror)
                s.mirror = None
            log.info("device disconnected")


@app.post("/api/test/turn")
async def test_turn(request: Request, text: str) -> dict:
    """Doar de pe Mac: o fraza in sesiunea terminalului, ca si cum ar fi spusa (teste de oglinda)."""
    if request.client is None or request.client.host not in ("127.0.0.1", "::1"):
        raise HTTPException(403)
    s = next((x for x in SESSIONS if x.device == "esp32"), None)
    if not s:
        raise HTTPException(404, "terminalul nu e legat")
    await s.stop_speaking()
    asyncio.create_task(agent.turn(s, text))
    return {"ok": True, "mirror": s.mirror is not None}


async def _drop(sock: WebSocket, code: int = 4000) -> None:
    try:
        await sock.close(code=code)
    except Exception:  # noqa: BLE001
        pass


# The ESP32's Wi-Fi drops the socket now and then (often while music streams) and reconnects in 2-3 s.
# The music keeps playing over its own HTTP connection, so the new session takes over the old one's
# queue, music screen and conversation instead of starting blank (else no next song after this one).
_KEPT: dict[str, tuple[float, dict]] = {}


def _keep(s: Session) -> None:
    if s.device == "esp32":
        _KEPT[s.device] = (time.monotonic(), {k: getattr(s, k) for k in
                           ("history", "queue", "qpos", "music_on", "music_screen", "known_names", "quiz")})


def _restore(s: Session) -> None:
    kept = _KEPT.pop(s.device, None)
    if kept and time.monotonic() - kept[0] < 120:
        for k, v in kept[1].items():
            setattr(s, k, v)
        log.info("session restored after a reconnect (music %s)", "on" if s.music_on else "off")


async def _heard(s: Session, pcm: bytes, live: stt.Live | None = None) -> None:
    t0 = time.monotonic()
    await s.show("think")
    hint = stt.HINT
    if s.quiz:  # the lesson's own words, so "tilacoide" is not heard as something else
        hint = f"{s.quiz.title}: {', '.join(s.quiz.terms[:12])}. " + hint
    loud = stt.level(pcm)
    text = await stt.transcribe(pcm, prompt=hint, terms=s.quiz.terms[:30] if s.quiz else [], live=live)
    log.info("heard in %.2fs (%.1fs audio, level %.0f): %r", time.monotonic() - t0, len(pcm) / 32000, loud, text)
    _keep_recording(pcm, text)
    if s.music_on:
        await s.send({"t": "music", "action": "unduck"})
    if loud == 0 and len(pcm) >= 16000:  # exact digital silence for a second: the mic is muted or blocked
        await s.show("face", mood="curious")
        s.say("Nu primesc nimic de la microfon. Verifică dacă e pornit.")
        return
    if not text:
        await s.show("face", mood="curious")
        s.say("N-am auzit bine. Ține butonul apăsat cât vorbești.")
        return
    await s.send({"t": "heard", "text": text})
    await agent.turn(s, text)


def _keep_recording(pcm: bytes, text: str) -> None:
    """Every push-to-talk is saved with what was understood: real voices to test new STT models on."""
    stamp = time.strftime("%Y%m%d-%H%M%S")
    RECORDINGS.mkdir(exist_ok=True)
    (RECORDINGS / f"{stamp}.wav").write_bytes(stt.pcm_to_wav(pcm))
    (RECORDINGS / f"{stamp}.txt").write_text(text)


async def _stop_alarm(s: Session, snooze: bool = False, quiet: bool = False) -> None:
    """Stopped on one terminal = stopped on all of them; only the one pressed speaks (and snoozes once)."""
    if s.ringing and s.ringing.get("kind") == "timer":
        snooze = False  # a finished timer has nothing to put off
    for other in list(SESSIONS):
        if other is not s and other.ringing:
            await other.stop_alarm(quiet=True)
    await s.stop_alarm(snooze=snooze, quiet=quiet)


async def _button(s: Session, button: str) -> None:
    if s.ringing:  # any button stops the alarm, ▶ gives nine more minutes
        await _stop_alarm(s, snooze=button == "right")
        return
    if s.reminding:  # the reminder was seen
        s.reminding, s.sticky = False, False
        await s.stop_speaking()
        await s.show("face", mood="happy")
        return
    if s.screen.get("view") == "calendar" and button in ("left", "right", "up", "down"):
        step = {"left": -1, "right": 1, "up": -7, "down": 7}[button]
        await s.show_calendar((s.cal_day or date.today()) + timedelta(days=step))
        return
    if button == "B":
        s.explain = None
        await s.stop_speaking()
        if s.music_on:
            await s.music("stop")
        s.quiz = None
        s.sticky = False
        await s.show("face", mood="calm")
    elif button == "right" and s.quiz and s.explain and not s.quiz.result:
        # an explanation asked before answering: back to the same question
        s.explain = None
        await s.stop_speaking()
        await s.show("card", **agent._question_card(s.quiz))
    elif button == "right" and s.quiz:
        await s.stop_speaking()
        await agent.quiz_next(s)
    elif button == "right" and s.music_on:
        await s.music("next")
    elif button == "left" and s.music_on:
        await s.music("prev")


async def announce(text: str, card: dict | None = None) -> None:
    """Say something on every connected terminal (e.g. a lesson just arrived)."""
    for s in list(SESSIONS):
        if card:
            await s.show("card", **card)
        s.say(text)
        s.history.append({"role": "assistant", "content": text})


# Lessons

@app.post("/api/lessons")
async def lesson_upload(photo: list[UploadFile] = File(...)) -> dict:
    raws = [await p.read() for p in photo]
    if not raws:
        raise HTTPException(400, "nicio poză")
    try:
        lesson = await lessons.from_photos(raws)
    except Exception as e:  # noqa: BLE001
        log.exception("lesson failed")
        raise HTTPException(502, f"Nu am putut citi poza: {e}") from e
    n = len(lesson["data"].get("questions", []))
    from .llm import warm
    import types

    asyncio.create_task(warm(agent.system_prompt(types.SimpleNamespace(quiz=None)), agent.TOOLS))
    await announce(
        f"Am primit lecția de {lesson['subject'].lower()}: {lesson['title']}. Am pregătit {n} întrebări. Vrei să te ascult acum?",
        {"kind": "info", "title": lesson["subject"], "body": lesson["title"], "footer": f"{n} întrebări gata"},
    )
    return lesson


@app.get("/api/lessons")
def lesson_list() -> list[dict]:
    return db.lessons_list()


@app.get("/api/lessons/{lesson_id}")
def lesson_one(lesson_id: int) -> dict:
    lesson = db.lesson_get(lesson_id)
    if not lesson:
        raise HTTPException(404)
    return lesson


@app.delete("/api/lessons/{lesson_id}")
def lesson_delete(lesson_id: int) -> dict:
    db.execute("DELETE FROM lessons WHERE id=?", (lesson_id,))
    return {"ok": True}


@app.get("/api/photos/{name}")
def photo(name: str) -> FileResponse:
    path = (UPLOADS / name).resolve()
    if path.parent != UPLOADS.resolve() or not path.exists():
        raise HTTPException(404)
    return FileResponse(path)


# Music

@app.get("/api/music/stream/{token}.mp3")
async def music_stream(token: str) -> StreamingResponse:
    if token not in music.STREAMS:
        raise HTTPException(404)
    return StreamingResponse(music.stream_mp3(token), media_type="audio/mpeg", headers={"Cache-Control": "no-store"})


@app.get("/api/music/pcm")
async def music_pcm(u: str, rate: int = 24000) -> StreamingResponse:
    """The same song as raw 8-bit mono PCM, for the ESP32 (its DAC cannot decode mp3)."""
    if u.startswith("/api/music/stream/"):
        src = f"http://127.0.0.1:8787{u}"
    elif u.startswith("https://"):
        src = u  # a 30 s preview
    else:
        raise HTTPException(400)
    proc = await asyncio.create_subprocess_exec(
        "ffmpeg", "-loglevel", "error", "-i", src, "-vn", "-ac", "1", "-ar", str(min(max(rate, 8000), 48000)),
        "-f", "u8", "pipe:1", stdout=asyncio.subprocess.PIPE)

    sr = min(max(rate, 8000), 48000)

    async def gen():
        # paced: at most 0.3 s ahead of playback, LESS than the ESP32's music buffer (0.42 s), so nothing waits
        # unread in its network stack: at 0.6 s the unread music filled it and starved the WebSocket and even ping
        # (Wi-Fi fine, music still flowing, everything else dropped for 15-20 s)
        t0, sent = None, 0
        try:
            while chunk := await proc.stdout.read(2048):
                if t0 is None:
                    t0 = time.monotonic()
                ahead = sent / sr - (time.monotonic() - t0)
                if ahead > 0.3:
                    await asyncio.sleep(ahead - 0.3)
                sent += len(chunk)
                yield chunk
        finally:
            if proc.returncode is None:
                proc.kill()

    return StreamingResponse(gen(), media_type="application/octet-stream", headers={"Cache-Control": "no-store"})


# Planner, profile, moods

class PlannerIn(BaseModel):
    title: str
    subject: str = ""
    due: str
    kind: str = "tema"


@app.get("/api/planner")
def planner() -> list[dict]:
    return db.planner_list(include_done=True)


@app.post("/api/planner")
def planner_add(p: PlannerIn) -> dict:
    return {"id": db.planner_add(p.title, p.subject, p.due, p.kind)}


@app.patch("/api/planner/{pid}")
def planner_patch(pid: int, body: dict) -> dict:
    db.execute("UPDATE planner SET done=? WHERE id=?", (1 if body.get("done") else 0, pid))
    return {"ok": True}


@app.delete("/api/planner/{pid}")
def planner_delete(pid: int) -> dict:
    db.execute("DELETE FROM planner WHERE id=?", (pid,))
    return {"ok": True}


# Alarms (the phone sees and edits what the terminal was told)

class AlarmIn(BaseModel):
    time: str
    date: str = ""
    label: str = ""


@app.get("/api/alarms")
def alarms() -> list[dict]:
    rows = db.rows("SELECT id, at, label FROM alarms WHERE done = 0 AND kind = 'alarm' ORDER BY at")
    return [{**r, "when": agent.alarm_when(r["at"])} for r in rows]


@app.post("/api/alarms")
async def alarm_add(a: AlarmIn) -> dict:
    out, line = await agent.run_tool(_Quiet(), "alarm_set", a.model_dump())
    if not line:
        raise HTTPException(400, out)
    await _status_all()
    return {"ok": True, "said": line}


@app.delete("/api/alarms/{aid}")
async def alarm_delete(aid: int) -> dict:
    db.execute("UPDATE alarms SET done = 1 WHERE id = ?", (aid,))
    await _status_all()
    return {"ok": True}


class _Quiet:
    """A stand-in session for tools run from the phone: nothing to show or say."""

    async def status(self) -> None:
        pass


async def _status_all() -> None:
    for s in list(SESSIONS):
        await s.status()


@app.get("/api/calendar")
def calendar(month: str = "") -> dict:
    """Everything on each day of a month (YYYY-MM), for the app's calendar."""
    try:
        first = date.fromisoformat(f"{month}-01") if month else date.today().replace(day=1)
    except ValueError:
        raise HTTPException(400, "month = YYYY-MM")
    nxt = (first + timedelta(days=32)).replace(day=1)
    days: dict[str, list] = {}
    d = first
    while d < nxt:
        items = agent.day_items(d)
        if items:
            days[d.isoformat()] = items
        d += timedelta(days=1)
    return {"month": first.isoformat()[:7], "days": days}


class ReminderIn(BaseModel):
    text: str
    time: str
    date: str = ""


@app.post("/api/reminders")
async def reminder_add(r: ReminderIn) -> dict:
    out, line = await agent.run_tool(_Quiet(), "reminder_set", r.model_dump())
    if not line:
        raise HTTPException(400, out)
    await _status_all()
    return {"ok": True, "said": line}


@app.get("/api/reminders")
def reminders() -> list[dict]:
    rows = db.rows("SELECT id, at, label FROM alarms WHERE done = 0 AND kind = 'reminder' ORDER BY at")
    return [{**r, "when": agent.alarm_when(r["at"])} for r in rows]


@app.get("/api/stats")
def stats() -> dict:
    """How the oral quizzes went, per lesson, for the progress card in the app."""
    rows = db.rows("""SELECT l.id, l.subject, l.title,
                        SUM(q.verdict = 'corect') AS corect, SUM(q.verdict = 'partial') AS partial,
                        SUM(q.verdict = 'gresit') AS gresit, MAX(q.created_at) AS last
                      FROM quiz_results q JOIN lessons l ON l.id = q.lesson_id
                      GROUP BY l.id ORDER BY last DESC""")
    total = {k: sum(r[k] or 0 for r in rows) for k in ("corect", "partial", "gresit")}
    return {"lessons": rows, "total": total, "count": db.rows("SELECT COUNT(*) AS n FROM lessons")[0]["n"]}


@app.get("/api/profile")
def profile() -> list[dict]:
    return db.rows("SELECT * FROM facts ORDER BY id")


@app.delete("/api/profile/{fid}")
def profile_delete(fid: int) -> dict:
    db.execute("DELETE FROM facts WHERE id=?", (fid,))
    return {"ok": True}


@app.get("/api/moods")
def moods() -> list[dict]:
    return db.rows("SELECT * FROM moods ORDER BY id DESC LIMIT 30")


# Voices

@app.get("/api/voices")
def voices() -> dict:
    return {"current": db.setting("voice", tts.DEFAULT_VOICE), "voices": [{"id": k, "label": v[3]} for k, v in tts.VOICES.items()]}


class SampleIn(BaseModel):
    voice: str
    text: str


@app.post("/api/voices/sample")
async def voice_sample(body: SampleIn) -> Response:
    t0 = time.monotonic()
    pcm = await tts.synthesize(body.text[:400], body.voice)
    if not pcm:
        raise HTTPException(502, "vocea nu a răspuns")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(tts.RATE)
        w.writeframes(pcm)
    return Response(buf.getvalue(), media_type="audio/wav", headers={"X-Synth-Seconds": f"{time.monotonic() - t0:.2f}"})


@app.post("/api/settings")
def settings(body: dict) -> dict:
    if body.get("voice") in tts.VOICES:
        db.set_setting("voice", body["voice"])
    return {"voice": db.setting("voice", tts.DEFAULT_VOICE)}


@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "terminals": len(SESSIONS)}
