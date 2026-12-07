// The terminal as it will sit on the desk: two speakers, the 2.4" screen, mic, 4 direction buttons + A + B.

import { useCallback, useEffect, useRef, useState } from "react";
import { Rich, Screen } from "./Screen";
import { useTerminal } from "./useTerminal";
import { KIOSK } from "../api";

// Recorded sessions in sim/public/demos (made with server/tools/record_demo.py while our PC was on)
const DEMOS = [
  { id: "bio", title: "Ascultarea la biologie", sub: "fotosinteza: răspuns corect, răspuns greșit, explicație" },
  { id: "agenda", title: "Alarmă și timer", sub: "alarma de mâine, timerul pe ecran, soneria" },
  { id: "explica", title: "Explicații și engleză", sub: "logaritmii cu formule, conversație în engleză" },
];

// ?curat in the address hides everything under the terminal (for filming)
const CLEAN = new URLSearchParams(location.search).has("curat");

const KEYS: Record<string, string> = { ArrowUp: "up", ArrowDown: "down", ArrowLeft: "left", ArrowRight: "right", KeyB: "B", Escape: "B" };

export function Device() {
  const t = useTerminal();
  const micSpectrum = useCallback((out: Uint8Array) => t.audio.micSpectrum(out), [t.audio]);
  const [panel, setPanel] = useState(!KIOSK);
  const stage = useRef<HTMLDivElement>(null);

  // the public simulator fits any window, a phone included
  useEffect(() => {
    if (!KIOSK) return;
    const fit = () => {
      const el = stage.current;
      if (!el) return;
      el.style.zoom = "1";
      const z = Math.min(1, (innerWidth - 24) / el.offsetWidth, (innerHeight - 24) / el.offsetHeight);
      el.style.zoom = String(z);
    };
    fit();
    addEventListener("resize", fit);
    return () => removeEventListener("resize", fit);
  }, []);
  const [typed, setTyped] = useState("");
  const [pressed, setPressed] = useState<string>("");
  const left = useRef<HTMLDivElement>(null);
  const right = useRef<HTMLDivElement>(null);

  // speakers pulse with the voice
  useEffect(() => {
    let raf = 0;
    const tick = () => {
      const lvl = t.audio.voiceLevel();
      for (const el of [left.current, right.current]) el?.style.setProperty("--pulse", lvl.toFixed(3));
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [t.audio]);

  // keyboard: hold Space = A (talk), arrows = cross, B / Esc = B, H = side panel
  useEffect(() => {
    const down = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).tagName === "INPUT") return;
      if (e.code === "Space") {
        e.preventDefault();
        if (!e.repeat) {
          setPressed("A");
          talkDown();
        }
      } else if (KEYS[e.code] && !e.repeat) {
        setPressed(KEYS[e.code]);
        t.button(KEYS[e.code]);
      } else if (e.code === "KeyH" && !e.repeat && !KIOSK) setPanel((p) => !p);
    };
    const up = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).tagName === "INPUT") return;
      if (e.code === "Space") {
        e.preventDefault();
        t.pttUp();
      }
      setPressed("");
    };
    window.addEventListener("keydown", down);
    window.addEventListener("keyup", up);
    return () => {
      window.removeEventListener("keydown", down);
      window.removeEventListener("keyup", up);
    };
  }, [t]);

  const talkDown = () => {
    if (t.demo) t.stopDemo();
    t.pttDown();
  };
  const led = t.talking ? "rec" : t.screen.view === "think" ? "think" : t.audio.speaking ? "speak" : t.connected ? "on" : "off";

  return (
    <div className="desk" onPointerDown={() => !t.ready && t.start()}>
      <div className="stage" ref={stage}>
        <div className="terminal">
          <div className="t-top">
            <span className={`t-led led-${led}`} />
            <span className="t-mic" title="microfon">
              <i />
              <i />
              <i />
            </span>
          </div>
          <div className="t-front">
            <div className="speaker" ref={left}>
              <div className="grille" />
            </div>
            <div className="t-center">
              <div className="bezel">
                <div className="lcd-wrap">
                  <Screen screen={t.screen} subtitle={t.subtitle} micSpectrum={micSpectrum} ready={t.ready} musicPos={() => [t.audio.music.currentTime, t.audio.music.duration, t.audio.musicLoading]} volume={t.volume} volumeAt={t.volumeAt} nextAlarm={t.nextAlarm} today={t.today} idle={t.idle} />
                </div>
              </div>
              <div className="controls">
                <div className="dpad">
                  {(["up", "left", "right", "down"] as const).map((d) => (
                    <button key={d} className={`dp dp-${d} ${pressed === d ? "is-down" : ""}`} onPointerDown={() => t.button(d)} aria-label={d} />
                  ))}
                </div>
                <div className="ab">
                  <button
                    className={`btn-round btn-b ${pressed === "B" ? "is-down" : ""}`}
                    onPointerDown={() => t.button("B")}
                  >
                    B
                  </button>
                  <button
                    className={`btn-round btn-a ${t.talking ? "is-down" : ""}`}
                    onPointerDown={(e) => {
                      (e.target as HTMLElement).setPointerCapture(e.pointerId);
                      talkDown();
                    }}
                    onPointerUp={() => t.pttUp()}
                  >
                    A
                  </button>
                </div>
              </div>
            </div>
            <div className="speaker" ref={right}>
              <div className="grille" />
            </div>
          </div>
        </div>
        <div className="shadow" />
        {!CLEAN && <section className="demos" onPointerDown={(e) => e.stopPropagation()}>
          <p className="demos-title">{t.connected ? "Lerna e pornit: ține A (sau Space) și vorbește. Sau ascultă o înregistrare:" : "Calculatorul cu AI-ul lui Lerna nu e pornit acum. Ascultă o înregistrare reală:"}</p>
          <div className="demos-row">
            {DEMOS.map((d) => (
              <button key={d.id} className={`demo-btn ${t.demo?.id === d.id ? "on" : ""}`} onClick={() => (t.demo?.id === d.id ? t.stopDemo() : t.playDemo(d.id))}>
                <b>{t.demo?.id === d.id ? (t.demo.loading ? "Se încarcă…" : "■ Oprește") : "▶ " + d.title}</b>
                <small>{d.sub}</small>
              </button>
            ))}
          </div>
          {t.demo?.said ? <p className="demos-said">🎙 <b>Alexandru:</b> „{t.demo.said}”</p> : null}
          <p className="demos-note">Înregistrări reale. Vocea elevului: Alexandru, din echipa Lerna AI, înregistrat în simulator (28-31 octombrie). Ecranele și vocea lui Lerna: exact cum au venit de la serverul nostru pe 2 noiembrie 2026, netăiate; am scurtat doar pauzele dintre replici, nu timpul în care Lerna se gândește.</p>
        </section>}
      </div>


      {panel && (
        <aside className="side">
          <div className="side-head">
            <b>Simulator Lerna</b>
            <span className={t.connected ? "ok" : "bad"}>{t.connected ? "conectat" : "fără server"}</span>
          </div>
          {t.micError ? <p className="err">Microfon indisponibil: {t.micError}. Poți scrie mai jos.</p> : null}
          <p className="side-help">
            Ține <kbd>Space</kbd> (sau butonul A) cât vorbești. <kbd>B</kbd> oprește. <kbd>↑</kbd><kbd>↓</kbd> volum, <kbd>←</kbd><kbd>→</kbd> piesa.{" "}
            <kbd>H</kbd> ascunde panoul.
          </p>
          <div className="side-log">
            {t.log.map((l, i) => (
              <div key={i} className={l.startsWith("Tu:") ? "me" : "lerna"}>
                <Rich text={l} />
              </div>
            ))}
          </div>
          <form
            className="side-type"
            onSubmit={(e) => {
              e.preventDefault();
              if (!typed.trim()) return;
              if (!t.ready) t.start();
              t.sendText(typed);
              setTyped("");
            }}
          >
            <input value={typed} onChange={(e) => setTyped(e.target.value)} placeholder="sau scrie aici (doar pentru test)" />
          </form>
          <a className="side-link" href="/app" target="_blank">
            aplicația de telefon →
          </a>
          <a className="side-link" href="/voices" target="_blank">
            alege vocea →
          </a>
        </aside>
      )}
    </div>
  );
}
