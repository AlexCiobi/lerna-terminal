"""Record a real session with Lerna for the public simulator's recorded demos.

His saved voice recordings (server/data/recordings/*.wav, 16 kHz mono) are streamed to the running
server exactly like the simulator's microphone while A is held. Everything the server sends back
(screens, subtitles, sounds, alarms and Lerna's voice) is saved with the time it arrived, so the
simulator can replay it 1:1 (sim/src/device/useTerminal.ts, playDemo). Nothing is edited.

    uv run --with websockets python server/tools/record_demo.py bio
"""
import asyncio
import json
import subprocess
import sys
import time
from pathlib import Path

import websockets

ROOT = Path(__file__).resolve().parents[2]
REC = ROOT / "server" / "data" / "recordings"
OUT = ROOT / "sim" / "public" / "demos"
WS = "ws://localhost:8787/ws/device"

SCENARIOS = {
    "bio": [
        ("say", "20261028-134625"),   # „Mă poți asculta la testul la biologie?”
        ("say", "20261028-134647"),   # „Energia luminoasă în energie chimică.”
        ("btn", "right"),             # the next question
        ("say", "20261028-134712"),   # „În tulpină, în niște organite, celule.” (wrong: tilacoide)
        ("say", "20261028-153355"),   # „De ce?”
    ],
    "agenda": [
        ("say", "20261028-170036"),   # „Poți să-mi pui o alarmă pentru mâine la ora 8 dimineața?”
        ("say", "20261028-170126"),   # „Pune-mi un timer de 15 secunde, te rog.”
        ("ring", 40),                 # wait for the timer to ring
        ("pause", 3),
        ("btn", "B"),                 # stop the ringing
        ("say", "20261028-170105"),   # „Anulează alarma, te rog.” (leaves his real alarm list as it was)
    ],
    "explica": [
        ("say", "20261028-154337"),   # „OK, acum ajută-mă, zi-mi ce-s logaritmii.”
        ("say", "20261028-154001"),   # „Can we practice English? Yesterday, I go to the cinema with my friends.”
    ],
}


class Recorder:
    def __init__(self, ws):
        self.ws = ws
        self.t0 = time.monotonic()
        self.events: list[dict] = []
        self.pcm: list[tuple[float, bytes, int]] = []   # (ms, bytes, rate)
        self.rate = 24000
        self.last = time.monotonic()
        self.play_end = 0.0
        self.rang = False
        self.spoke = 0   # audio_end messages seen (each sentence of Lerna ends with one)

    def ms(self) -> float:
        return round((time.monotonic() - self.t0) * 1000)

    async def listen(self) -> None:
        async for msg in self.ws:
            now = time.monotonic()
            self.last = now
            if isinstance(msg, bytes):
                self.pcm.append((self.ms(), msg, self.rate))
                self.events.append({"at": self.ms(), "k": "pcm", "i": len(self.pcm) - 1})
                self.play_end = max(self.play_end, now) + len(msg) / 2 / self.rate
                continue
            m = json.loads(msg)
            if m.get("t") == "audio_begin":
                self.rate = m.get("rate", self.rate)
            if m.get("t") == "audio_end":
                self.spoke += 1
            if m.get("t") == "alarm" and m.get("action") == "start":
                self.rang = True
            self.events.append({"at": self.ms(), "k": "msg", "m": m})
            if m.get("t") in ("heard", "screen"):
                print(f"  {self.ms() / 1000:6.1f}s {m.get('t')}: {m.get('text') or m.get('view')}", flush=True)

    async def answered(self, before: int, limit: float = 90) -> None:
        """Wait until Lerna has started talking back (the model thinks in silence first)."""
        end = time.monotonic() + limit
        while self.spoke <= before and time.monotonic() < end:
            await asyncio.sleep(0.2)
        await self.settle(quiet=4)

    async def settle(self, quiet: float = 2.5, limit: float = 120) -> None:
        start = time.monotonic()
        while time.monotonic() - start < limit:
            now = time.monotonic()
            if now - self.last >= quiet and now >= self.play_end + 1.0:
                return
            await asyncio.sleep(0.2)

    async def say(self, rec_id: str, out: Path) -> None:
        wav = REC / f"{rec_id}.wav"
        pcm = wav.read_bytes()[44:]
        name = f"elev_{rec_id}.mp3"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-ac", "1", "-b:a", "64k", str(out / name)], check=True)
        print(f"> {rec_id}: {(REC / f'{rec_id}.txt').read_text().strip()[:80]}", flush=True)
        self.events.append({"at": self.ms(), "k": "mic", "f": name})
        before = self.spoke
        await self.ws.send(json.dumps({"t": "ptt", "state": "down"}))
        step = 1280   # 40 ms of 16 kHz PCM16, sent in real time like the microphone
        for i in range(0, len(pcm), step):
            await self.ws.send(pcm[i:i + step])
            await asyncio.sleep(0.04)
        await asyncio.sleep(0.35)
        await self.ws.send(json.dumps({"t": "ptt", "state": "up"}))
        self.events.append({"at": self.ms(), "k": "mic_end"})
        self.last = time.monotonic()
        await self.answered(before)


async def record(name: str) -> None:
    out = OUT / name
    out.mkdir(parents=True, exist_ok=True)
    for f in out.glob("*"):
        f.unlink()
    async with websockets.connect(WS, max_size=None) as ws:
        await ws.send(json.dumps({"t": "hello", "device": "demo-recorder", "fw": "0.1", "screen": [320, 240]}))
        r = Recorder(ws)
        task = asyncio.create_task(r.listen())
        await r.settle(quiet=1.5, limit=10)
        r.t0 = time.monotonic()
        r.events.clear()
        r.pcm.clear()
        for kind, arg in SCENARIOS[name]:
            if kind == "say":
                await r.say(arg, out)
            elif kind == "btn":
                r.events.append({"at": r.ms(), "k": "msg_btn", "id": arg})
                before = r.spoke
                await ws.send(json.dumps({"t": "btn", "id": arg, "action": "press"}))
                r.last = time.monotonic()
                if arg == "right":
                    await r.answered(before, limit=30)
                else:
                    await r.settle()
            elif kind == "ring":
                limit = time.monotonic() + arg
                while not r.rang and time.monotonic() < limit:
                    await asyncio.sleep(0.2)
            elif kind == "pause":
                await asyncio.sleep(arg)
        await r.settle(quiet=3)
        end = r.ms() + 500
        task.cancel()

    # consecutive voice chunks become one file each (mp3, much smaller than raw PCM)
    events, seg, n = [], None, 0
    def flush():
        nonlocal seg, n
        if seg:
            raw = b"".join(seg["parts"])
            f = f"lerna_{n:02d}.mp3"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(seg["rate"]), "-ac", "1", "-i", "-",
                            "-b:a", "64k", str(out / f)], input=raw, check=True)
            events.append({"at": seg["at"], "k": "voice", "f": f})
            n += 1
            seg = None
    for e in sorted(r.events, key=lambda e: e["at"]):
        if e["k"] == "pcm":
            at, b, rate = r.pcm[e["i"]]
            if seg and seg["rate"] == rate:
                seg["parts"].append(b)
            else:
                flush()
                seg = {"at": at, "rate": rate, "parts": [b]}
            continue
        flush()
        if e["k"] != "msg_btn":
            events.append(e)
    flush()
    # The recorder waits generously after each answer; that wait is not Lerna's. Cut the silence between the end
    # of her voice and his next line to 1.5 s. Her thinking time (his line -> her first word) is never touched.
    durs = {e["f"]: float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out / e["f"])],
                                         capture_output=True, text=True).stdout or 0) for e in events if e["k"] == "voice"}
    shift, play_end, fixed = 0.0, 0.0, []
    for e in events:
        at = e["at"] - shift
        if e["k"] == "mic" and play_end and at > play_end + 1500:
            shift += at - (play_end + 1500)
            at = play_end + 1500
        if e["k"] == "voice":
            play_end = max(play_end, at) + durs[e["f"]] * 1000
        fixed.append({**e, "at": round(at)})
    events = fixed
    end = max(end - shift, play_end + 1500)
    events.append({"at": round(end), "k": "end"})
    (out / "session.json").write_text(json.dumps({"recorded": time.strftime("%Y-%m-%d %H:%M"), "scenario": name, "events": events}, ensure_ascii=False))
    print(f"saved {out} ({len(events)} events, {end / 1000:.0f} s)")


if __name__ == "__main__":
    for n in sys.argv[1:] or list(SCENARIOS):
        asyncio.run(record(n))
