// The phone companion: photograph a lesson, browse the library, keep the planner and the alarms,
// see how the quizzes went, what Lerna remembers, and pick her voice.

import { API } from "../api";
import { useEffect, useRef, useState } from "react";

type LessonRow = { id: number; created_at: string; subject: string; title: string; summary: string[]; questions: number };
type Lesson = {
  id: number;
  subject: string;
  title: string;
  created_at: string;
  photos: string[];
  data: {
    summary: string[];
    terms: { term: string; def: string }[];
    formulas: string[];
    flashcards: { q: string; a: string }[];
    questions: { q: string; answer: string; hint?: string }[];
    transcript: string;
  };
};
type PlanRow = { id: number; title: string; subject: string; kind: string; due: string; done: number };
type Fact = { id: number; text: string };
type Mood = { id: number; score: number; note: string; created_at: string };
type Alarm = { id: number; at: string; label: string; when: string };
type Stats = {
  lessons: { id: number; subject: string; title: string; corect: number; partial: number; gresit: number }[];
  total: { corect: number; partial: number; gresit: number };
  count: number;
};
type Voice = { id: string; label: string };
type DayItem = { kind: string; text: string; sub: string; done: boolean };
const KIND_RO: Record<string, string> = { test: "test", tema: "temă", obiectiv: "obiectiv", reminder: "reminder", alarm: "alarmă", altceva: "altceva" };
const MONTHS_RO = ["ianuarie", "februarie", "martie", "aprilie", "mai", "iunie", "iulie", "august", "septembrie", "octombrie", "noiembrie", "decembrie"];
const iso = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

/** The month with a dot per kind of thing on each day; tap a day to see it. Same data as the terminal's calendar. */
function MonthCalendar({ refresh }: { refresh: number }) {
  const [month, setMonth] = useState(() => new Date(new Date().getFullYear(), new Date().getMonth(), 1));
  const [days, setDays] = useState<Record<string, DayItem[]>>({});
  const [picked, setPicked] = useState(iso(new Date()));
  useEffect(() => {
    fetch(`${API}/api/calendar?month=${iso(month).slice(0, 7)}`).then((r) => r.json()).then((d) => setDays(d.days || {}));
  }, [month, refresh]);
  const first = (month.getDay() + 6) % 7; // Monday first
  const count = new Date(month.getFullYear(), month.getMonth() + 1, 0).getDate();
  const cells: (number | null)[] = [...Array(first).fill(null), ...Array.from({ length: count }, (_, i) => i + 1)];
  const today = iso(new Date());
  const items = days[picked] || [];
  return (
    <div className="mcal">
      <div className="mcal-head">
        <button onClick={() => setMonth(new Date(month.getFullYear(), month.getMonth() - 1, 1))}>‹</button>
        <b>
          {MONTHS_RO[month.getMonth()]} {month.getFullYear()}
        </b>
        <button onClick={() => setMonth(new Date(month.getFullYear(), month.getMonth() + 1, 1))}>›</button>
      </div>
      <div className="mcal-grid">
        {["L", "M", "M", "J", "V", "S", "D"].map((d, i) => (
          <span key={`h${i}`} className="mcal-dow">
            {d}
          </span>
        ))}
        {cells.map((d, i) => {
          if (!d) return <span key={i} />;
          const key = iso(new Date(month.getFullYear(), month.getMonth(), d));
          const kinds = [...new Set((days[key] || []).filter((x) => !x.done).map((x) => x.kind))];
          return (
            <button key={i} className={`mcal-day ${key === today ? "today" : ""} ${key === picked ? "sel" : ""}`} onClick={() => setPicked(key)}>
              {d}
              <i>
                {kinds.slice(0, 3).map((k) => (
                  <b key={k} className={`dot dot-${k}`} />
                ))}
              </i>
            </button>
          );
        })}
      </div>
      <div className="mcal-day-list">
        {items.length === 0 ? <p className="empty">Zi liberă.</p> : null}
        {items.map((it, i) => (
          <div key={i} className={`mcal-item mk-${it.kind} ${it.done ? "done" : ""}`}>
            <small>{KIND_RO[it.kind] ?? it.kind}</small>
            <span>{it.text}</span>
            {it.sub ? <em>{it.sub}</em> : null}
          </div>
        ))}
      </div>
    </div>
  );
}

function ReminderForm({ onAdded }: { onAdded: () => void }) {
  const [text, setText] = useState("");
  const [day, setDay] = useState(iso(new Date()));
  const [time, setTime] = useState("18:00");
  const [said, setSaid] = useState("");
  return (
    <form
      className="plan-add"
      onSubmit={(e) => {
        e.preventDefault();
        if (!text.trim()) return;
        fetch(`${API}/api/reminders`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ text, date: day, time }) })
          .then((r) => r.json())
          .then((r) => {
            setSaid(r.said || r.detail || "");
            setText("");
            onAdded();
          });
      }}
    >
      <input placeholder="Amintește-mi să… (ex. sun la bunica)" value={text} onChange={(e) => setText(e.target.value)} />
      <div className="row">
        <input type="date" value={day} onChange={(e) => setDay(e.target.value)} />
        <input type="time" value={time} onChange={(e) => setTime(e.target.value)} />
        <button>Pune</button>
      </div>
      {said ? <p className="ok">{said}</p> : null}
    </form>
  );
}

const DAYS = ["dum", "lun", "mar", "mie", "joi", "vin", "sâm"];
const fmtDay = (iso: string) => {
  const d = new Date(iso + "T12:00:00");
  return `${DAYS[d.getDay()]} ${d.getDate()}.${String(d.getMonth() + 1).padStart(2, "0")}`;
};

export function PhoneApp() {
  const [tab, setTab] = useState<"lectii" | "agenda" | "alarme" | "eu">("lectii");
  const [open, setOpen] = useState<Lesson | null>(null);
  return (
    <div className="phone">
      <header className="ph-head">
        <div className="ph-logo">lerna</div>
        <div className="ph-sub">caietul tău, pe terminal</div>
      </header>
      <main className="ph-main">
        {open ? <LessonView lesson={open} onBack={() => setOpen(null)} /> : null}
        {!open && tab === "lectii" && <Lessons onOpen={setOpen} />}
        {!open && tab === "agenda" && <Planner />}
        {!open && tab === "alarme" && <Alarms />}
        {!open && tab === "eu" && <Me />}
      </main>
      <nav className="ph-tabs">
        {([
          ["lectii", "Lecții"],
          ["agenda", "Agendă"],
          ["alarme", "Alarme"],
          ["eu", "Eu"],
        ] as const).map(([id, label]) => (
          <button key={id} className={tab === id && !open ? "on" : ""} onClick={() => (setOpen(null), setTab(id))}>
            {label}
          </button>
        ))}
      </nav>
    </div>
  );
}

function Lessons({ onOpen }: { onOpen: (l: Lesson) => void }) {
  const [rows, setRows] = useState<LessonRow[]>([]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [elapsed, setElapsed] = useState(0);
  const input = useRef<HTMLInputElement>(null);
  const load = () => fetch(API + "/api/lessons").then((r) => r.json()).then(setRows).catch(() => setErr("Serverul nu răspunde."));
  useEffect(() => {
    load();
  }, []);
  useEffect(() => {
    if (!busy) return;
    setElapsed(0);
    const id = setInterval(() => setElapsed((e) => e + 1), 1000);
    return () => clearInterval(id);
  }, [busy]);

  const upload = async (files: FileList | null) => {
    if (!files?.length) return;
    setBusy(true);
    setErr("");
    const fd = new FormData();
    Array.from(files).slice(0, 4).forEach((f) => fd.append("photo", f));
    try {
      const r = await fetch(API + "/api/lessons", { method: "POST", body: fd });
      if (!r.ok) throw new Error((await r.json()).detail ?? "eroare");
      const lesson: Lesson = await r.json();
      await load();
      onOpen(lesson);
    } catch (e) {
      setErr(String((e as Error).message));
    } finally {
      setBusy(false);
      if (input.current) input.current.value = "";
    }
  };

  return (
    <>
      <button className="snap" disabled={busy} onClick={() => input.current?.click()}>
        {busy ? (
          <>
            <span className="snap-spin" />
            Lerna citește lecția... {elapsed}s
          </>
        ) : (
          <>
            <span className="snap-icon">◉</span>
            Fotografiază lecția
          </>
        )}
      </button>
      <input ref={input} type="file" accept="image/*" capture="environment" multiple hidden onChange={(e) => upload(e.target.files)} />
      <p className="snap-help">Caiet, tablă sau fișă. Până la 4 poze odată. Terminalul îți spune când e gata.</p>
      {err ? <p className="err">{err}</p> : null}
      <h2 className="ph-h2">Biblioteca ta</h2>
      {rows.length === 0 ? <p className="empty">Încă nicio lecție. Fă o poză la ce ai scris azi la oră.</p> : null}
      <div className="lesson-list">
        {rows.map((l) => (
          <button key={l.id} className="lesson-row" onClick={() => fetch(`${API}/api/lessons/${l.id}`).then((r) => r.json()).then(onOpen)}>
            <span className={`subj subj-${l.subject.toLowerCase().slice(0, 4)}`}>{l.subject}</span>
            <b>{l.title}</b>
            <small>
              {l.questions} întrebări · {l.created_at.slice(8, 10)}.{l.created_at.slice(5, 7)}
            </small>
          </button>
        ))}
      </div>
    </>
  );
}

function LessonView({ lesson, onBack }: { lesson: Lesson; onBack: () => void }) {
  const [flip, setFlip] = useState<Record<number, boolean>>({});
  const d = lesson.data;
  return (
    <div className="lesson">
      <button className="back" onClick={onBack}>
        ← înapoi
      </button>
      <span className={`subj subj-${lesson.subject.toLowerCase().slice(0, 4)}`}>{lesson.subject}</span>
      <h1>{lesson.title}</h1>
      <div className="tip">Spune-i terminalului: „Ascultă-mă la {lesson.subject.toLowerCase()}”</div>
      {lesson.photos?.length ? (
        <div className="photos">
          {lesson.photos.map((p) => (
            <img key={p} src={document.documentElement.classList.contains("offline-demo") ? `/snapshot/photos_${p}` : `${API}/api/photos/${p}`} alt="poza lecției" />
          ))}
        </div>
      ) : null}
      <h3>Pe scurt</h3>
      <ul>{d.summary.map((s, i) => <li key={i}>{s}</li>)}</ul>
      {d.formulas.length ? (
        <>
          <h3>Formule</h3>
          {d.formulas.map((f, i) => (
            <div className="formula" key={i}>{f}</div>
          ))}
        </>
      ) : null}
      {d.terms.length ? (
        <>
          <h3>Termeni</h3>
          <dl>
            {d.terms.map((t, i) => (
              <div key={i}>
                <dt>{t.term}</dt>
                <dd>{t.def}</dd>
              </div>
            ))}
          </dl>
        </>
      ) : null}
      {d.flashcards.length ? (
        <>
          <h3>Carduri (apasă să întorci)</h3>
          <div className="cards">
            {d.flashcards.map((c, i) => (
              <button key={i} className={`flash ${flip[i] ? "flipped" : ""}`} onClick={() => setFlip((f) => ({ ...f, [i]: !f[i] }))}>
                {flip[i] ? c.a : c.q}
              </button>
            ))}
          </div>
        </>
      ) : null}
      <h3>Întrebări pentru ascultare ({d.questions.length})</h3>
      <ol className="qs">{d.questions.map((q, i) => <li key={i}>{q.q}</li>)}</ol>
      <button
        className="danger"
        onClick={() => {
          if (confirm(`Ștergi lecția „${lesson.title}”?`)) fetch(`${API}/api/lessons/${lesson.id}`, { method: "DELETE" }).then(onBack);
        }}
      >
        Șterge lecția
      </button>
    </div>
  );
}

function Planner() {
  const [rows, setRows] = useState<PlanRow[]>([]);
  const [title, setTitle] = useState("");
  const [subject, setSubject] = useState("");
  const [due, setDue] = useState(new Date(Date.now() + 86400000).toISOString().slice(0, 10));
  const [kind, setKind] = useState("test");
  const [refresh, setRefresh] = useState(0);
  const load = () =>
    fetch(API + "/api/planner")
      .then((r) => r.json())
      .then((r) => (setRows(r), setRefresh((n) => n + 1)));
  useEffect(() => {
    load();
    const id = setInterval(load, 4000);
    return () => clearInterval(id);
  }, []);
  return (
    <>
      <h2 className="ph-h2">Calendar</h2>
      <MonthCalendar refresh={refresh} />
      <h2 className="ph-h2">Ce urmează</h2>
      <p className="snap-help">Sau spune-i terminalului: „Am test la mate joi”, „Obiectiv: termin capitolul 3 până vineri”, „Amintește-mi la 6 să sun la bunica.”</p>
      <div className="plan-list">
        {rows.length === 0 ? <p className="empty">Agenda e goală.</p> : null}
        {rows.map((p) => (
          <label key={p.id} className={`plan-row ${p.done ? "done" : ""}`}>
            <input
              type="checkbox"
              checked={!!p.done}
              onChange={(e) => fetch(`${API}/api/planner/${p.id}`, { method: "PATCH", headers: { "content-type": "application/json" }, body: JSON.stringify({ done: e.target.checked }) }).then(load)}
            />
            <span className={`kind kind-${p.kind}`}>{{ tema: "temă" }[p.kind] ?? p.kind}</span>
            <span className="plan-text">
              <b>{p.subject}</b> {p.title}
            </span>
            <span className="plan-due">{fmtDay(p.due)}</span>
            <button
              className="x"
              aria-label="șterge"
              onClick={(e) => {
                e.preventDefault();
                fetch(`${API}/api/planner/${p.id}`, { method: "DELETE" }).then(load);
              }}
            >
              ×
            </button>
          </label>
        ))}
      </div>
      <form
        className="plan-add"
        onSubmit={(e) => {
          e.preventDefault();
          if (!title.trim()) return;
          fetch(API + "/api/planner", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ title, subject, due, kind }) }).then(() => {
            setTitle("");
            load();
          });
        }}
      >
        <input placeholder="Ce? (ex. capitolul 3)" value={title} onChange={(e) => setTitle(e.target.value)} />
        <input placeholder="Materia" value={subject} onChange={(e) => setSubject(e.target.value)} />
        <div className="row">
          <select value={kind} onChange={(e) => setKind(e.target.value)}>
            <option value="test">test</option>
            <option value="tema">temă</option>
            <option value="obiectiv">obiectiv</option>
            <option value="altceva">altceva</option>
          </select>
          <input type="date" value={due} onChange={(e) => setDue(e.target.value)} />
          <button>Adaugă</button>
        </div>
      </form>
      <h2 className="ph-h2">Reminder la o oră</h2>
      <ReminderForm onAdded={load} />
    </>
  );
}

function Alarms() {
  const [rows, setRows] = useState<Alarm[]>([]);
  const [time, setTime] = useState("07:00");
  const [label, setLabel] = useState("");
  const [said, setSaid] = useState("");
  const load = () => fetch(API + "/api/alarms").then((r) => r.json()).then(setRows);
  useEffect(() => {
    load();
    const id = setInterval(load, 4000);
    return () => clearInterval(id);
  }, []);
  return (
    <>
      <h2 className="ph-h2">Alarme</h2>
      <p className="snap-help">Sau spune-i terminalului: „Trezește-mă mâine la 7.” Sună până apeși un buton; ▶ amână 9 minute.</p>
      <div className="plan-list">
        {rows.length === 0 ? <p className="empty">Nicio alarmă pusă.</p> : null}
        {rows.map((a) => (
          <div key={a.id} className="alarm-row">
            <span className="alarm-big">{a.at.slice(11, 16)}</span>
            <span className="plan-text">
              <b>{a.when.split(", la")[0]}</b>
              {a.label ? <small> · {a.label}</small> : null}
            </span>
            <button className="x" aria-label="anulează" onClick={() => fetch(`${API}/api/alarms/${a.id}`, { method: "DELETE" }).then(load)}>
              ×
            </button>
          </div>
        ))}
      </div>
      <form
        className="plan-add"
        onSubmit={(e) => {
          e.preventDefault();
          fetch(API + "/api/alarms", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ time, label }) })
            .then((r) => r.json())
            .then((r) => {
              setSaid(r.said || "");
              setLabel("");
              load();
            });
        }}
      >
        <div className="row">
          <input type="time" value={time} onChange={(e) => setTime(e.target.value)} />
          <input placeholder="pentru ce? (opțional)" value={label} onChange={(e) => setLabel(e.target.value)} />
          <button>Pune</button>
        </div>
        {said ? <p className="ok">{said}</p> : null}
      </form>
    </>
  );
}

function Progress() {
  const [st, setSt] = useState<Stats | null>(null);
  useEffect(() => {
    fetch(API + "/api/stats").then((r) => r.json()).then(setSt);
  }, []);
  if (!st) return null;
  const all = st.total.corect + st.total.partial + st.total.gresit;
  const pct = (n: number, of: number) => (of ? Math.round((100 * n) / of) : 0);
  return (
    <>
      <h2 className="ph-h2">Cum înveți</h2>
      <div className="stats">
        <div><b>{st.count}</b><small>lecții pozate</small></div>
        <div><b>{all}</b><small>răspunsuri la ascultare</small></div>
        <div><b>{pct(st.total.corect, all)}%</b><small>corecte</small></div>
      </div>
      {st.lessons.map((l) => {
        const n = (l.corect || 0) + (l.partial || 0) + (l.gresit || 0);
        return (
          <div key={l.id} className="prog-row">
            <span>
              <b>{l.title}</b> <small>{l.subject}</small>
            </span>
            <div className="prog-bar" title={`${l.corect} corecte, ${l.partial} parțial, ${l.gresit} greșite`}>
              <i className="c" style={{ width: `${pct(l.corect || 0, n)}%` }} />
              <i className="p" style={{ width: `${pct(l.partial || 0, n)}%` }} />
              <i className="g" style={{ width: `${pct(l.gresit || 0, n)}%` }} />
            </div>
          </div>
        );
      })}
      {all ? <p className="snap-help">Verde: corect · galben: parțial · roșu: de repetat. Spune-i „Ascultă-mă la …” ca să crească.</p> : null}
    </>
  );
}

function VoicePick() {
  const [voices, setVoices] = useState<Voice[]>([]);
  const [cur, setCur] = useState("");
  useEffect(() => {
    fetch(API + "/api/voices").then((r) => r.json()).then((d) => (setVoices(d.voices), setCur(d.current)));
  }, []);
  return (
    <>
      <h2 className="ph-h2">Vocea lui Lerna</h2>
      <select
        className="voice-select"
        value={cur}
        onChange={(e) => {
          setCur(e.target.value);
          fetch(API + "/api/settings", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ voice: e.target.value }) });
        }}
      >
        {voices.map((v) => (
          <option key={v.id} value={v.id}>
            {v.label}
          </option>
        ))}
      </select>
      <p className="snap-help">
        Le poți asculta pe toate la <a href="/voices">pagina cu voci</a>.
      </p>
    </>
  );
}

function Me() {
  const [facts, setFacts] = useState<Fact[]>([]);
  const [moods, setMoods] = useState<Mood[]>([]);
  const load = () => {
    fetch(API + "/api/profile").then((r) => r.json()).then(setFacts);
    fetch(API + "/api/moods").then((r) => r.json()).then(setMoods);
  };
  useEffect(load, []);
  const face = ["", "😞", "😕", "😐", "🙂", "😄"];
  return (
    <>
      <Progress />
      <h2 className="ph-h2">Ce știe Lerna despre tine</h2>
      <p className="snap-help">Totul stă pe calculatorul tău, nu la o firmă de AI. Poți șterge orice.</p>
      {facts.length === 0 ? <p className="empty">Încă nimic. Spune-i cum te cheamă și în ce clasă ești.</p> : null}
      {facts.map((f) => (
        <div className="fact" key={f.id}>
          <span>{f.text}</span>
          <button onClick={() => fetch(`${API}/api/profile/${f.id}`, { method: "DELETE" }).then(load)}>șterge</button>
        </div>
      ))}
      <h2 className="ph-h2">Cum te-ai simțit</h2>
      {moods.length === 0 ? <p className="empty">Lerna te întreabă din când în când cum a fost ziua.</p> : null}
      <div className="moods">
        {moods.map((m) => (
          <div key={m.id} className="mood">
            <span className="mood-face">{face[m.score]}</span>
            <span>{m.note || "fără notă"}</span>
            <small>{m.created_at.slice(8, 10)}.{m.created_at.slice(5, 7)}</small>
          </div>
        ))}
      </div>
      <VoicePick />
    </>
  );
}
