// Pick the terminal's voice by ear: same sentence, every voice, how long each took.

import { API } from "../api";
import { useEffect, useRef, useState } from "react";

type Voice = { id: string; label: string };

const DEFAULT_TEXT =
  "Salut, Andrei! Am primit lecția de biologie despre fotosinteză. Hai să te ascult: în ce parte a cloroplastului are loc faza de lumină?";

export function Voices() {
  const [voices, setVoices] = useState<Voice[]>([]);
  const [current, setCurrent] = useState("");
  const [text, setText] = useState(DEFAULT_TEXT);
  const [busy, setBusy] = useState("");
  const [took, setTook] = useState<Record<string, string>>({});
  const player = useRef(new Audio());

  useEffect(() => {
    fetch(API + "/api/voices").then((r) => r.json()).then((d) => (setVoices(d.voices), setCurrent(d.current)));
  }, []);

  const play = async (id: string) => {
    setBusy(id);
    try {
      const r = await fetch(API + "/api/voices/sample", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ voice: id, text }) });
      if (!r.ok) throw new Error("vocea nu a răspuns");
      setTook((t) => ({ ...t, [id]: `${r.headers.get("X-Synth-Seconds")} s` }));
      player.current.src = URL.createObjectURL(await r.blob());
      await player.current.play();
    } catch (e) {
      setTook((t) => ({ ...t, [id]: String((e as Error).message) }));
    } finally {
      setBusy("");
    }
  };

  const choose = (id: string) =>
    fetch(API + "/api/settings", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ voice: id }) })
      .then((r) => r.json())
      .then((d) => setCurrent(d.voice));

  return (
    <div className="voices">
      <h1>Alege vocea Lernei</h1>
      <p>Aceeași frază, fiecare voce. „Timp” e cât a durat generarea: cu cât e mai mic, cu atât terminalul răspunde mai repede.</p>
      <textarea value={text} onChange={(e) => setText(e.target.value)} rows={3} />
      {voices.map((v) => (
        <div key={v.id} className={`voice-row ${current === v.id ? "chosen" : ""}`}>
          <div>
            <b>{v.label}</b>
            <small>{took[v.id] ? `timp: ${took[v.id]}` : v.id}</small>
          </div>
          <button onClick={() => play(v.id)} disabled={!!busy}>
            {busy === v.id ? "..." : "▶ ascultă"}
          </button>
          <button className="pick" onClick={() => choose(v.id)} disabled={current === v.id}>
            {current === v.id ? "aleasă" : "alege"}
          </button>
        </div>
      ))}
    </div>
  );
}
