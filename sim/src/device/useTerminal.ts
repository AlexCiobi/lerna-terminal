// The device side of docs/PROTOCOL.md: one WebSocket, screen state, voice and music.

import { useCallback, useEffect, useRef, useState } from "react";
import { wsUrl } from "../api";
import { TerminalAudio } from "./audio";

export type Screen = { view: string; [k: string]: any };

export function useTerminal() {
  const audio = useRef(new TerminalAudio()).current;
  const ws = useRef<WebSocket | null>(null);
  const rate = useRef(24000);
  const [connected, setConnected] = useState(false);
  const [screen, setScreen] = useState<Screen>({ view: "boot" });
  const [subtitle, setSubtitle] = useState("");
  const [heard, setHeard] = useState("");
  const [log, setLog] = useState<string[]>([]);
  const [ready, setReady] = useState(false);
  const [talking, setTalking] = useState(false);
  const [volume, setVolumeState] = useState(0.8);
  const [volumeAt, setVolumeAt] = useState(0);
  const [nextAlarm, setNextAlarm] = useState("");
  const [today, setToday] = useState("");
  // idle: the face has been on screen for a while with nothing going on, so the terminal shows the clock
  const [idle, setIdle] = useState(false);
  const lastActivity = useRef(Date.now());
  const touch = () => {
    lastActivity.current = Date.now();
    setIdle(false);
  };

  // What the screen shows follows the voice: a sentence's text appears when its audio starts playing,
  // and anything after it (the next card, the face at the end) waits until the voice has finished.
  const timers = useRef<number[]>([]);
  const due = useRef(0);
  const withVoice = useRef<(() => void)[]>([]); // the screen and subtitle of the sentence about to play
  const voiceWait = useRef(0);
  const at = (ms: number, fn: () => void) => {
    const when = Math.max(performance.now() + ms, due.current);
    due.current = when;
    const id = window.setTimeout(() => {
      timers.current = timers.current.filter((x) => x !== id);
      fn();
    }, when - performance.now());
    timers.current.push(id);
  };
  const afterVoice = (fn: () => void) => at(audio.queuedSeconds * 1000, fn);
  const flushWithVoice = () => {
    window.clearTimeout(voiceWait.current);
    const fns = withVoice.current;
    withVoice.current = [];
    fns.forEach((fn) => afterVoice(fn));
  };
  const onNextVoice = (fn: () => void) => {
    // a card and its subtitle both wait for the same sentence; neither pushes the other out early
    withVoice.current.push(fn);
    window.clearTimeout(voiceWait.current);
    voiceWait.current = window.setTimeout(flushWithVoice, 4000); // no audio came (voice failed): show it anyway
  };
  const dropPending = () => {
    timers.current.forEach((id) => window.clearTimeout(id));
    timers.current = [];
    due.current = 0;
    window.clearTimeout(voiceWait.current);
    withVoice.current = [];
  };

  const handle = useRef<(data: ArrayBuffer | string | Record<string, any>, pcmRate?: number) => void>(() => {});
  const replaying = useRef(false);
  const [demo, setDemo] = useState<{ id: string; said: string; loading: boolean } | null>(null);
  const demoTimers = useRef<number[]>([]);

  const send = useCallback((m: object) => {
    if (ws.current?.readyState === WebSocket.OPEN) ws.current.send(JSON.stringify(m));
  }, []);

  useEffect(() => {
    let stop = false;
    let retry: number | undefined;
    const onMsg = (data: ArrayBuffer | string | Record<string, any>, pcmRate?: number) => {
      if (data instanceof ArrayBuffer) {
        const wait = audio.playPcm(data, pcmRate ?? rate.current);
        if (withVoice.current.length) {
          const fns = withVoice.current;
          withVoice.current = [];
          window.clearTimeout(voiceWait.current);
          fns.forEach((fn) => at(wait * 1000, fn));
        }
        return;
      }
      const m = typeof data === "string" ? JSON.parse(data) : data;
      switch (m.t) {
        case "screen": {
          touch();
          const { t: _t, with_voice, ...rest } = m;
          const apply = () => {
            setScreen(rest as Screen);
            if (m.view !== "talk") setSubtitle("");
          };
          if (with_voice) onNextVoice(apply);
          else afterVoice(apply);
          break;
        }
        case "subtitle":
          onNextVoice(() => setSubtitle(m.text));
          break;
        case "heard":
          setHeard(m.text);
          setLog((l) => [...l.slice(-30), `Tu: ${m.text}`]);
          break;
        case "audio_begin":
          rate.current = m.rate;
          break;
        case "audio_end":
          if (withVoice.current.length) flushWithVoice();
          break;
        case "audio_stop":
          audio.stopVoice();
          dropPending();
          break;
        case "sound":
          audio.sound(m.id);
          break;
        case "alarm":
          if (m.action === "start") audio.alarmStart();
          else audio.alarmStop();
          touch();
          break;
        case "status":
          setNextAlarm(m.next_alarm || "");
          setToday(m.today || "");
          break;
        case "music":
          if (m.action === "play") audio.playMusic(m.url);
          else if (m.action === "pause") audio.pauseMusic();
          else if (m.action === "resume") audio.resumeMusic();
          else if (m.action === "stop") audio.stopMusic();
          else if (m.action === "duck") audio.duck();
          else if (m.action === "unduck") audio.unduck();
          break;
      }

    };
    handle.current = onMsg;
    const connect = () => {
      const sock = new WebSocket(wsUrl("/ws/device"));
      sock.binaryType = "arraybuffer";
      ws.current = sock;
      sock.onopen = () => {
        setConnected(true);
        // mirror: cand terminalul adevarat e legat, Chrome arata ce arata el si da doar microfonul si boxele (?singur = sesiune proprie)
        sock.send(JSON.stringify({ t: "hello", device: "sim", fw: "0.1", screen: [320, 240], mirror: !/[?&]singur\b/.test(location.search) }));
      };
      sock.onclose = (e) => {
        setConnected(false);
        if (e.code === 4001) { document.title = "Lerna (deschis în alt tab)"; return; }   // alt tab a devenit oglinda terminalului
        if (!stop) retry = window.setTimeout(connect, 1500);
      };
      sock.onmessage = (e) => {
        if (!replaying.current) onMsg(e.data);
      };
    };
    connect();
    let tLvl = 0;
    audio.onPcm = (pcm) => {
      if (ws.current?.readyState !== WebSocket.OPEN) return;
      ws.current.send(pcm);
      // oglinda: terminalul deseneaza unda din nivelul microfonului laptopului (media valorilor, ca pe placa)
      const now = performance.now();
      if (now - tLvl < 40) return;
      tLvl = now;
      const a = new Int16Array(pcm);
      let sum = 0;
      for (let i = 0; i < a.length; i++) sum += Math.abs(a[i]);
      send({ t: "lvl", v: Math.round(sum / Math.max(1, a.length)) });
    };
    audio.onMusicState = (state) => send({ t: "music_state", state });
    return () => {
      stop = true;
      window.clearTimeout(retry);
      ws.current?.close();
    };
  }, [audio, send]);

  useEffect(() => {
    const id = window.setInterval(() => {
      const quiet = !audio.speaking && !audio.ringing && !talking;
      if (!quiet) lastActivity.current = Date.now();
      setIdle(quiet && screen.view === "face" && Date.now() - lastActivity.current > 20_000);
    }, 1000);
    return () => window.clearInterval(id);
  }, [audio, screen.view, talking]);

  // the subtitle strip goes away ~1 s after the voice stops, so the card underneath is readable again
  useEffect(() => {
    if (!subtitle) return;
    let quiet = 0;
    const id = window.setInterval(() => {
      quiet = audio.speaking ? 0 : quiet + 1;
      if (quiet >= 3) setSubtitle("");
    }, 400);
    return () => window.clearInterval(id);
  }, [subtitle, audio]);

  // Oglinda: tot ce apare pe ecranul de aici apare si pe terminal, in aceeasi clipa (serverul il trimite mai departe).
  useEffect(() => {
    if (screen.view !== "boot") send({ t: "show", screen });
  }, [screen, send]);
  useEffect(() => {
    send({ t: "show", subtitle });
  }, [subtitle, send]);
  useEffect(() => {
    if (screen.view !== "music") return;
    const id = window.setInterval(() => send({ t: "mpos", sec: Math.floor(audio.music.currentTime || 0), paused: audio.music.paused }), 500);
    return () => window.clearInterval(id);
  }, [screen.view, audio, send]);

  // the subtitle of the talk view also feeds the side log
  useEffect(() => {
    if (screen.view === "talk" && screen.text) setLog((l) => (l[l.length - 1] === `Lerna: ${screen.text}` ? l : [...l.slice(-30), `Lerna: ${screen.text}`]));
  }, [screen]);
  useEffect(() => {
    if (subtitle) setLog((l) => [...l.slice(-30), `Lerna: ${subtitle}`]);
  }, [subtitle]);

  const [micError, setMicError] = useState("");
  const start = useCallback(async () => {
    await audio.init();
    setMicError(audio.micError);
    setReady(true);
  }, [audio]);

  const pttDown = useCallback(async () => {
    if (!ready) await start();
    audio.stopVoice();
    audio.alarmStop();
    dropPending();
    touch();
    send({ t: "ptt", state: "down" }); // first, so the server keeps the 300 ms before the press (the first syllable)
    audio.startRecording();
    setScreen({ view: "listen" }); // the bars follow the voice from the first moment, not after the server answers
    setSubtitle("");
    setTalking(true);
  }, [audio, ready, send, start]);

  const pttUp = useCallback(async () => {
    setTalking(false);
    await audio.stopRecording();
    send({ t: "ptt", state: "up" });
  }, [audio, send]);

  const button = useCallback(
    (id: string) => {
      touch();
      if (audio.ringing) {
        // any button stops the alarm at once (▶ asks the server for nine more minutes)
        audio.alarmStop();
        send({ t: "btn", id, action: "press" });
        return;
      }
      const explain = document.querySelector<HTMLElement>(".card-explain .card-body");
      if (explain && (id === "up" || id === "down")) {
        // on an explanation the arrows scroll the text instead of changing the volume
        explain.scrollBy({ top: id === "up" ? -54 : 54 });
        return;
      }
      if (document.querySelector(".v-calendar") && id !== "A") {
        // on the calendar the arrows move the day (the server redraws it)
        send({ t: "btn", id, action: "press" });
        return;
      }
      if (id === "up" || id === "down") {
        const v = Math.round((audio.musicVolume + (id === "up" ? 0.1 : -0.1)) * 10) / 10;
        audio.setVolume(v);
        setVolumeState(audio.musicVolume);
        setVolumeAt(Date.now());
      }
      if (id === "B") audio.stopVoice();
      send({ t: "btn", id, action: "press" });
    },
    [audio, send],
  );

  const sendText = useCallback((text: string) => send({ t: "text", text }), [send]);

  /** Plays a recorded session (sim/public/demos/<id>/session.json): his recorded voice as the microphone,
   * then Lerna's real messages and voice at the times they arrived. Nothing is generated here. */
  const stopDemo = useCallback(() => {
    demoTimers.current.forEach((id) => window.clearTimeout(id));
    demoTimers.current = [];
    replaying.current = false;
    audio.stopClip();
    audio.stopVoice();
    audio.alarmStop();
    dropPending();
    setDemo(null);
    setScreen({ view: "face", mood: "happy" });
    setSubtitle("");
  }, [audio]);

  const playDemo = useCallback(async (id: string) => {
    stopDemo();
    await audio.init(false); // the speakers only: a recording needs no microphone permission
    setReady(true);
    setDemo({ id, said: "", loading: true });
    const base = `/demos/${id}/`;
    const session: { events: { at: number; k: string; m?: any; f?: string }[] } = await (await fetch(base + "session.json")).json();
    const voice = new Map<string, [ArrayBuffer, number]>();
    await Promise.all(session.events.filter((e) => e.k === "voice").map(async (e) => voice.set(e.f!, await audio.decodePcm(base + e.f))));
    replaying.current = true;
    setDemo({ id, said: "", loading: false });
    const t0 = performance.now() + 300;
    (window as any).__demoStart = Date.now() + 300; // for recording the demo to video (video/build_video.py)
    for (const e of session.events) {
      const fire = () => {
        if (e.k === "msg") {
          if (e.m.t === "heard") setDemo((d) => (d ? { ...d, said: e.m.text } : d));
          if (e.m.t === "music") return; // the music stream lives on our server, not in the recording
          // a timer carries its end as a clock time from the day it was recorded: start it from now
          handle.current(e.m.ends_at && e.m.total ? { ...e.m, ends_at: Date.now() + e.m.total * 1000 } : e.m);
        } else if (e.k === "voice") {
          const [buf, r] = voice.get(e.f!)!;
          handle.current(buf.slice(0), r);
        } else if (e.k === "mic") {
          audio.stopVoice();
          dropPending();
          setScreen({ view: "listen" });
          setSubtitle("");
          setTalking(true);
          audio.playClip(base + e.f);
        } else if (e.k === "mic_end") {
          setTalking(false);
        } else if (e.k === "end") {
          replaying.current = false;
          setDemo(null);
        }
      };
      demoTimers.current.push(window.setTimeout(fire, Math.max(0, t0 + e.at - performance.now())));
    }
  }, [audio, stopDemo]);

  return { audio, micError, connected, screen, subtitle, heard, log, ready, start, talking, pttDown, pttUp, button, sendText, volume, volumeAt, nextAlarm, today, idle, demo, playDemo, stopDemo };
}
