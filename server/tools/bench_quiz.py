"""Measure the oral quiz end to end against the running server, the same way the terminal talks to it.

  text mode:  bench_quiz.py text  "answer 1" "answer 2" ...
  voice mode: bench_quiz.py voice rec1.wav rec2.wav ...   (16 kHz mono WAV, streamed in real time while "A" is held)

For each answer: the quiz is restarted on the Fotosinteza lesson and moved to the target question, then the answer
is sent. Logged (monotonic seconds): A released -> transcript ("heard"), -> verdict card, -> first voice audio.
Raw messages go to tools/bench_out/<stamp>.jsonl, the summary to stdout.
"""
from __future__ import annotations

import asyncio, json, sys, time, wave
from pathlib import Path

import websockets

URL = "ws://localhost:8787/ws/device"
TARGET = "Ce energie transformă planta"
OUT = Path(__file__).parent / "bench_out"; OUT.mkdir(exist_ok=True)
LOG = OUT / f"{time.strftime('%Y%m%d-%H%M%S')}.jsonl"


async def recv_until(ws, pred, timeout=60.0, sink=None):
    end = time.monotonic() + timeout
    while True:
        left = end - time.monotonic()
        if left <= 0:
            return None
        try:
            m = await asyncio.wait_for(ws.recv(), left)
        except asyncio.TimeoutError:
            return None
        t = time.monotonic()
        if isinstance(m, bytes):
            msg = {"t": "_audio_bytes", "n": len(m)}
        else:
            msg = json.loads(m)
        if sink is not None:
            sink.append((t, msg))
        if pred(msg):
            return t, msg


def is_question(m):
    return m.get("t") == "screen" and m.get("view") == "card" and TARGET in json.dumps(m, ensure_ascii=False)


async def to_target_question(ws):
    await ws.send(json.dumps({"t": "btn", "id": "B"}))
    await asyncio.sleep(0.6)
    await ws.send(json.dumps({"t": "text", "text": "Ascultă-mă la bio"}))
    for _ in range(8):
        got = await recv_until(ws, lambda m: m.get("t") == "screen" and m.get("view") == "card", 90)
        if not got:
            return False
        if is_question(got[1]):
            await recv_until(ws, lambda m: m.get("t") == "audio_end", 30)  # let it finish asking
            return True
        await recv_until(ws, lambda m: m.get("t") == "audio_end", 30)
        await ws.send(json.dumps({"t": "btn", "id": "right"}))
    return False


async def one(ws, label, send):
    assert await to_target_question(ws), "could not reach the target question"
    sink: list = []
    t_release = await send()
    heard = await recv_until(ws, lambda m: m.get("t") == "heard", 60, sink) if label.endswith(".wav") else None
    verdict = await recv_until(ws, lambda m: m.get("t") == "screen" and m.get("kind") == "result", 90, sink)
    voice = await recv_until(ws, lambda m: m.get("t") == "audio_begin", 60, sink)
    first_bytes = await recv_until(ws, lambda m: m.get("t") == "_audio_bytes", 30, sink)
    await recv_until(ws, lambda m: m.get("t") == "audio_end", 60, sink)
    subs = [m.get("text") for _, m in sink if m.get("t") == "subtitle"]
    row = {
        "input": label,
        "transcript": heard[1].get("text") if heard else None,
        "verdict": verdict[1].get("verdict") if verdict else None,
        "card_title": verdict[1].get("title") if verdict else None,
        "card_body": verdict[1].get("body") if verdict else None,
        "said": " ".join(x for x in subs if x),
        "release_to_text_s": round(heard[0] - t_release, 2) if heard else None,
        "text_to_verdict_s": round(verdict[0] - (heard[0] if heard else t_release), 2) if verdict else None,
        "verdict_to_voice_s": round(first_bytes[0] - verdict[0], 2) if verdict and first_bytes else None,
        "total_s": round(first_bytes[0] - t_release, 2) if first_bytes else None,
    }
    with LOG.open("a") as f:
        f.write(json.dumps({"row": row, "messages": [[round(t - t_release, 3), m] for t, m in sink]}, ensure_ascii=False) + "\n")
    return row


async def main():
    mode, items = sys.argv[1], sys.argv[2:]
    rows = []
    async with websockets.connect(URL, max_size=None) as ws:
        await ws.send(json.dumps({"t": "hello", "device": "bench"}))
        for it in items:
            if mode == "text":
                async def send(it=it):
                    await ws.send(json.dumps({"t": "text", "text": it}))
                    return time.monotonic()
            else:
                async def send(it=it):
                    w = wave.open(it); pcm = w.readframes(w.getnframes()); rate = w.getframerate()
                    assert rate == 16000 and w.getnchannels() == 1
                    await ws.send(json.dumps({"t": "ptt", "state": "down"}))
                    step = 3200  # 0.1 s of 16-bit audio, sent in real time like the terminal does
                    for i in range(0, len(pcm), step):
                        await ws.send(pcm[i:i + step]); await asyncio.sleep(0.1)
                    await ws.send(json.dumps({"t": "ptt", "state": "up"}))
                    return time.monotonic()
            row = await one(ws, it if mode == "text" else Path(it).name, send)
            rows.append(row)
            print(json.dumps(row, ensure_ascii=False), flush=True)
    print("log:", LOG)


asyncio.run(main())
