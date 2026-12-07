// The 320 x 240 screen. Every view uses plain boxes and text so it ports 1:1 to LVGL on the ESP32.

import { useEffect, useRef, useState } from "react";
import type { Screen as ScreenState } from "./useTerminal";

type Props = {
  screen: ScreenState;
  subtitle: string;
  micSpectrum: (out: Uint8Array) => boolean;
  ready: boolean;
  musicPos: () => [number, number, boolean];
  volume: number;
  volumeAt: number;
  nextAlarm: string;
  today: string;
  idle: boolean;
};

export function Screen({ screen, subtitle, micSpectrum, ready, musicPos, volume, volumeAt, nextAlarm, today, idle }: Props) {
  const v = screen.view;
  return (
    <div className="lcd">
      <StatusBar time={!(idle && v === "face")} />
      <div className="lcd-body">
        {!ready || v === "boot" ? <Boot ready={ready} /> : null}
        {ready && v === "face" && !idle && <Face mood={screen.mood ?? "happy"} />}
        {ready && v === "face" && idle && <Clock nextAlarm={nextAlarm} today={today} />}
        {ready && v === "calendar" && <Calendar s={screen} />}
        {ready && v === "alarm" && <Alarm s={screen} />}
        {ready && v === "listen" && <Listen mic={micSpectrum} />}
        {ready && v === "think" && <Think />}
        {ready && v === "talk" && <Talk text={screen.text ?? ""} />}
        {ready && v === "card" && <Card s={screen} />}
        {ready && v === "timer" && <Timer s={screen} />}
        {ready && v === "music" && <Music s={screen} pos={musicPos} />}
        {ready && v === "list" && <List s={screen} />}
      </div>
      {ready && subtitle && v !== "talk" ? <div className="lcd-sub"><Rich text={subtitle} /></div> : null}
      <VolumeBar volume={volume} at={volumeAt} />
    </div>
  );
}

/** Text with formulas: the server marks subscripts as _{a} and superscripts as ^{c} (log_{a} b, a^{c}). */
export function Rich({ text }: { text: string }) {
  const parts = text.split(/([_^]\{[^{}]*\})/);
  return (
    <span>
      {parts.map((p, i) =>
        p.startsWith("_{") ? <sub key={i}>{p.slice(2, -1)}</sub> : p.startsWith("^{") ? <sup key={i}>{p.slice(2, -1)}</sup> : p,
      )}
    </span>
  );
}

function useNow(ms = 1000) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), ms);
    return () => clearInterval(id);
  }, [ms]);
  return now;
}

function StatusBar({ time }: { time: boolean }) {
  const now = new Date(useNow(10_000));
  return (
    <div className="lcd-status">
      {/* hidden while the big clock is up: the time once is enough */}
      <span>{time ? now.toLocaleTimeString("ro-RO", { hour: "2-digit", minute: "2-digit" }) : ""}</span>
      <span className="lcd-brand">lerna</span>
      <span className="lcd-wifi">
        <i />
        <i />
        <i />
      </span>
    </div>
  );
}

function Boot({ ready }: { ready: boolean }) {
  return (
    <div className="v-boot">
      <div className="boot-logo">lerna</div>
      <div className="boot-hint">{ready ? "pornesc..." : "apasă oriunde ca să pornesc"}</div>
    </div>
  );
}

export function Eyes({ mood, small = false, look = "" }: { mood: string; small?: boolean; look?: string }) {
  return (
    <div className={`eyes mood-${mood} ${small ? "eyes-small" : ""} ${look}`}>
      <div className="eye" />
      <div className="eye" />
      {mood === "happy" || mood === "proud" ? <div className="cheeks"><i /><i /></div> : null}
    </div>
  );
}

const DAYS = ["duminică", "luni", "marți", "miercuri", "joi", "vineri", "sâmbătă"];
const MONTHS = ["ianuarie", "februarie", "martie", "aprilie", "mai", "iunie", "iulie", "august", "septembrie", "octombrie", "noiembrie", "decembrie"];

/** When nobody talks to it, the terminal is a desk clock. */
function Clock({ nextAlarm, today }: { nextAlarm: string; today: string }) {
  const now = new Date(useNow(1000));
  return (
    <div className="v-clock">
      <div className="clock-time">
        {now.getHours()}
        <span className="clock-colon">:</span>
        {String(now.getMinutes()).padStart(2, "0")}
      </div>
      <div className="clock-date">
        {DAYS[now.getDay()]}, {now.getDate()} {MONTHS[now.getMonth()]}
      </div>
      {today ? <div className="clock-today">azi: {today}</div> : null}
      {nextAlarm ? <div className="clock-alarm">⏰ {nextAlarm}</div> : null}
    </div>
  );
}

const KIND_LABEL: Record<string, string> = { test: "test", tema: "temă", obiectiv: "obiectiv", reminder: "reminder", alarm: "alarmă", altceva: "" };

/** The month: today ringed, the picked day filled, a dot per kind of thing on each day; that day's list beside it. */
function Calendar({ s }: { s: ScreenState }) {
  const todayIso: string = s.today;
  const [ty, tm, td] = todayIso.split("-").map(Number);
  const cells: (number | null)[] = [...Array(s.first_weekday).fill(null), ...Array.from({ length: s.days }, (_, i) => i + 1)];
  while (cells.length % 7) cells.push(null);
  return (
    <div className="v-calendar">
      <div className="cal-month">
        <div className="cal-head">
          {s.month_name} {s.year}
        </div>
        <div className="cal-grid">
          {["L", "M", "M", "J", "V", "S", "D"].map((d, i) => (
            <span key={`h${i}`} className="cal-dow">
              {d}
            </span>
          ))}
          {cells.map((d, i) => {
            const isToday = d === td && s.month === tm && s.year === ty;
            const marks: string[] = (d && s.marks?.[String(d)]) || [];
            return (
              <span key={i} className={`cal-day ${d === s.selected ? "sel" : ""} ${isToday ? "today" : ""}`}>
                {d ?? ""}
                {marks.length ? (
                  <i className="cal-dots">
                    {marks.slice(0, 3).map((k) => (
                      <b key={k} className={`dot-${k}`} />
                    ))}
                  </i>
                ) : null}
              </span>
            );
          })}
        </div>
      </div>
      <div className="cal-side">
        <div className="cal-day-title">{s.day_title}</div>
        {s.items?.length ? (
          s.items.map((it: any, i: number) => (
            <div key={i} className={`cal-item cal-${it.kind} ${it.done ? "done" : ""}`}>
              <span className="cal-kind">{KIND_LABEL[it.kind] ?? it.kind}</span>
              <span className="cal-text">{it.text}</span>
              {it.sub ? <span className="cal-sub">{it.sub}</span> : null}
            </div>
          ))
        ) : (
          <div className="cal-free">Zi liberă</div>
        )}
      </div>
      <div className="cal-footer">{s.footer}</div>
    </div>
  );
}

function Alarm({ s }: { s: ScreenState }) {
  return (
    <div className="v-alarm">
      <div className="alarm-bell">⏰</div>
      <div className="alarm-time">{s.time}</div>
      {s.label ? <div className="alarm-label">{s.label}</div> : null}
      <div className="alarm-footer">{s.footer}</div>
    </div>
  );
}

function Face({ mood }: { mood: string }) {
  return (
    <div className="v-face">
      <Eyes mood={mood} />
      <div className="face-hint">ține A apăsat și vorbește</div>
    </div>
  );
}

// Voice bands for each bar, from the middle outwards: low voice in the centre, consonants at the edges.
const BAR_BANDS = [[2, 4], [4, 6], [6, 9], [9, 13], [13, 18], [18, 25], [25, 34], [34, 46]];

function Listen({ mic }: { mic: (out: Uint8Array) => boolean }) {
  const bars = useRef<(HTMLElement | null)[]>([]);
  useEffect(() => {
    const spec = new Uint8Array(128);
    const level = new Array(15).fill(0);
    let raf = 0;
    const tick = (now: number) => {
      const live = mic(spec);
      for (let i = 0; i < 15; i++) {
        const d = Math.abs(i - 7); // mirrored around the centre bar
        const [a, b] = BAR_BANDS[d];
        let sum = 0;
        for (let k = a; k < b; k++) sum += spec[k];
        const band = live ? Math.max(0, sum / (b - a) / 255 - 0.12) / 0.88 : 0; // room hiss stays at the bottom
        // a travelling ripple on top, so it reads as a wave while you speak, and stays still when you don't
        const ripple = 0.72 + 0.28 * Math.sin(now / 90 - d * 0.9);
        const target = band * ripple;
        level[i] += (target - level[i]) * (target > level[i] ? 0.6 : 0.18); // fast up, slower down
        const el = bars.current[i];
        if (el) el.style.height = `${8 + Math.min(1, level[i]) * 70}px`;
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [mic]);
  return (
    <div className="v-listen">
      <Eyes mood="curious" small />
      <div className="wave">
        {Array.from({ length: 15 }, (_, i) => (
          <i key={i} ref={(el) => (bars.current[i] = el)} />
        ))}
      </div>
      <div className="listen-label">te ascult...</div>
    </div>
  );
}

function Think() {
  return (
    <div className="v-think">
      <Eyes mood="neutral" look="look-up" />
      <div className="dots">
        <i />
        <i />
        <i />
      </div>
    </div>
  );
}

function Talk({ text }: { text: string }) {
  return (
    <div className="v-talk">
      <Eyes mood="happy" small />
      <div className="talk-text"><Rich text={text} /></div>
    </div>
  );
}

function Card({ s }: { s: ScreenState }) {
  const kind = s.kind ?? "info";
  const body = useRef<HTMLDivElement>(null);
  // an explanation grows sentence by sentence: keep the newest line in view
  useEffect(() => {
    if (kind === "explain" && body.current) body.current.scrollTop = body.current.scrollHeight;
  }, [kind, s.body]);
  return (
    <div className={`v-card card-${kind} ${s.verdict ? `verdict-${s.verdict}` : ""}`}>
      <div className="card-title">
        {kind === "question" ? "ÎNTREBARE · " : kind === "formula" ? "FORMULĂ · " : ""}
        {kind === "result" ? (s.verdict === "corect" ? "✓ " : s.verdict === "gresit" ? "✗ " : "~ ") : ""}
        <Rich text={s.title ?? ""} />
      </div>
      <div className="card-body" ref={body}><Rich text={s.body ?? ""} /></div>
      {s.footer ? <div className="card-footer">{s.footer}</div> : null}
    </div>
  );
}

function Timer({ s }: { s: ScreenState }) {
  const now = useNow(250);
  const left = Math.max(0, Math.round((s.ends_at - now) / 1000));
  const frac = s.total ? left / s.total : 0;
  const r = 70;
  const c = 2 * Math.PI * r;
  return (
    <div className="v-timer">
      <svg width="170" height="170" viewBox="0 0 170 170">
        <circle cx="85" cy="85" r={r} className="ring-bg" />
        <circle cx="85" cy="85" r={r} className="ring" strokeDasharray={c} strokeDashoffset={c * (1 - frac)} transform="rotate(-90 85 85)" />
      </svg>
      <div className="timer-num">
        {String(Math.floor(left / 60)).padStart(2, "0")}:{String(left % 60).padStart(2, "0")}
      </div>
      <div className="timer-label">{s.label}</div>
    </div>
  );
}

const mmss = (x: number) => `${Math.floor(x / 60)}:${String(Math.floor(x % 60)).padStart(2, "0")}`;

function VolumeBar({ volume, at }: { volume: number; at: number }) {
  const now = useNow(200);
  if (!at || now - at > 1600) return null;
  return (
    <div className="lcd-vol">
      <span>volum</span>
      <div className="lcd-vol-bar">
        <i style={{ width: `${Math.round(volume * 100)}%` }} />
      </div>
      <b>{Math.round(volume * 100)}</b>
    </div>
  );
}

function Music({ s, pos }: { s: ScreenState; pos: () => [number, number, boolean] }) {
  useNow(500);
  const [cur, dur, loading] = pos();
  const total = Number.isFinite(dur) && dur > 0 ? dur : s.duration || 0;
  return (
    <div className="v-music">
      {s.cover ? <img src={s.cover} alt="" className="cover" /> : <div className="cover" />}
      <div className="music-meta">
        <div className="music-title">{s.title}</div>
        <div className="music-artist">{s.artist}</div>
        {s.album && s.album !== s.title ? <div className="music-album">{s.album}</div> : null}
        <div className="music-bar">
          <i style={{ width: `${total ? Math.min(100, (cur / total) * 100) : 0}%` }} />
        </div>
        <div className="music-time">
          <span>{loading ? "se pornește..." : mmss(cur || 0)}</span>
          <span>{total ? mmss(total) : "--:--"}</span>
        </div>
        <div className="music-src">{s.source} · ▲▼ volum · ◀ ▶ piesa · B stop</div>
      </div>
    </div>
  );
}

function List({ s }: { s: ScreenState }) {
  const items: { text: string; sub: string; done: boolean }[] = s.items ?? [];
  return (
    <div className="v-list">
      <div className="list-title">{s.title}</div>
      {items.length === 0 ? <div className="list-empty">nimic în agendă</div> : null}
      {items.slice(0, 4).map((it, i) => (
        <div className={`list-row ${it.done ? "done" : ""}`} key={i}>
          <span className="list-dot" />
          <div>
            <div className="list-text">{it.text}</div>
            <div className="list-sub">{it.sub}</div>
          </div>
        </div>
      ))}
    </div>
  );
}
