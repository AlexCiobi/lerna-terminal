"""The agent: system prompt, tools and one spoken turn (stream -> sentences -> voice)."""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from datetime import date, datetime, timedelta
from typing import Any

from . import db, safety
from .config import ASSISTANT_NAME
from .llm import MODEL, clean, client
from .music import build_queue, speakable
from .session import Quiz, Session

log = logging.getLogger("agent")

WEEKDAYS = ["luni", "marți", "miercuri", "joi", "vineri", "sâmbătă", "duminică"]
MONTHS = ["ianuarie", "februarie", "martie", "aprilie", "mai", "iunie", "iulie", "august",
          "septembrie", "octombrie", "noiembrie", "decembrie"]
MAX_HISTORY = 24


def ro_date(d: date) -> str:
    return f"{WEEKDAYS[d.weekday()]} {d.day} {MONTHS[d.month - 1]}"


def day_said(d: date) -> str:
    """How Lerna names a day in a sentence: 'Azi', 'Mâine, joi', 'Acum o săptămână, pe miercuri 21 octombrie'."""
    delta = (d - date.today()).days
    named = ro_date(d)
    if delta == 0:
        return f"Azi, {named},"[:-1]
    if delta == 1:
        return f"Mâine, {WEEKDAYS[d.weekday()]}"
    if delta == -1:
        return f"Ieri, {named}"
    if delta == -2:
        return f"Alaltăieri, {named}"
    if delta == -7:
        return f"Acum o săptămână, pe {named}"
    if delta == 7:
        return f"Peste o săptămână, pe {named}"
    if delta < 0:
        return f"Pe {named}, acum {-delta} zile"
    return f"Pe {named}" if delta > 6 else named[:1].upper() + named[1:]


def _next_at(time_s: str, date_s: str | None) -> datetime | None:
    """'08:00' (+ optional YYYY-MM-DD) -> the next such moment ('la 8' said at 22:00 = tomorrow at 8)."""
    m = re.match(r"^\s*(\d{1,2})[:.h]?(\d{2})?", str(time_s))
    if not m or int(m.group(1)) > 23 or int(m.group(2) or 0) > 59:
        return None
    now = datetime.now()
    try:
        day = date.fromisoformat(date_s) if date_s else now.date()
    except ValueError:
        day = now.date()
    at = datetime.combine(day, datetime.min.time()).replace(hour=int(m.group(1)), minute=int(m.group(2) or 0))
    return at + timedelta(days=1) if at <= now else at


_KIND_SAY = {"test": "test", "tema": "temă", "obiectiv": "obiectiv", "altceva": ""}


def day_items(day: date) -> list[dict[str, str]]:
    """What the student has on a day: tests, homework, goals, reminders, alarms (for the calendar and the clock)."""
    out = []
    for p in db.rows("SELECT * FROM planner WHERE due = ? ORDER BY done, id", (day.isoformat(),)):
        k = _KIND_SAY.get(p["kind"], "")
        text = f"{k} la {p['subject']}".strip() if p["subject"] and p["kind"] in ("test", "tema") else p["title"]
        detail = p["title"] if p["kind"] in ("test", "tema") else p["subject"]
        if detail and (detail.lower() in text.lower() or text.lower() in detail.lower()):
            detail = ""  # "Test la biologie" twice says nothing more
        out.append({"kind": p["kind"], "text": text[:1].upper() + text[1:], "sub": detail, "done": bool(p["done"]),
                    "say": f"{k} la {p['subject'].lower()}".strip() if p["kind"] in ("test", "tema") and p["subject"]
                    else f"{k}: {p['title'][:1].lower() + p['title'][1:]}".strip(": ")})
    for a in db.rows("SELECT at, label, kind FROM alarms WHERE done = 0 AND substr(at, 1, 10) = ? ORDER BY at", (day.isoformat(),)):
        t = a["at"][11:16].lstrip("0") if not a["at"][11:16].startswith("00") else a["at"][11:16]
        if a["kind"] == "reminder":
            out.append({"kind": "reminder", "text": a["label"], "sub": f"la {t}", "done": False, "say": f"la {t}, {a['label']}"})
        else:
            out.append({"kind": "alarm", "text": f"Alarmă {t}", "sub": a["label"], "done": False, "say": f"alarmă la {t}"})
    return out


def duration(minutes: float) -> str:
    """0.25 -> '15 secunde', 1 -> 'un minut', 25 -> '25 de minute', 1.5 -> '1 minut și 30 de secunde'."""
    total = round(minutes * 60)
    m, sec = divmod(total, 60)
    def n(x: int, one: str, many: str) -> str:
        return one if x == 1 else f"{x} {many}" if x % 100 < 20 and x % 100 != 0 or x < 20 else f"{x} de {many}"
    parts = [n(m, "un minut", "minute")] if m else []
    if sec:
        parts.append(n(sec, "o secundă", "secunde"))
    return " și ".join(parts) or "câteva secunde"


_REL = {-14: " (acum două săptămâni)", -7: " (acum o săptămână)", -2: " (alaltăieri)", -1: " (ieri)", 0: " (azi)", 1: " (mâine)",
        2: " (poimâine)", 7: " (peste o săptămână)", 14: " (peste două săptămâni)"}


def alarm_when(at: str) -> str:
    """'2026-10-29T08:00' -> 'mâine, joi, la 8:00' (how Lerna says it and the clock shows it)."""
    t = datetime.fromisoformat(at)
    days = (t.date() - date.today()).days
    day = "azi" if days == 0 else "mâine" if days == 1 else ro_date(t.date())
    if days == 1:
        day += f", {WEEKDAYS[t.weekday()]}"
    return f"{day}, la {t.hour}:{t.minute:02d}"


def next_alarm() -> str:
    """The next alarm for the idle clock ('' when none)."""
    r = db.rows("SELECT at FROM alarms WHERE done = 0 AND kind = 'alarm' ORDER BY at LIMIT 1")
    if not r:
        return ""
    t = datetime.fromisoformat(r[0]["at"])
    days = (t.date() - date.today()).days
    day = "azi" if days == 0 else "mâine" if days == 1 else WEEKDAYS[t.weekday()]
    return f"{day} {t.hour}:{t.minute:02d}"


TOOLS: list[dict[str, Any]] = [
    {"name": "remember_fact", "description": "Ține minte ceva important despre elev, pe termen lung (nume, clasă, materii preferate, examene, ce muzică îi place). Nu salva lucruri banale.",
     "input_schema": {"type": "object", "properties": {"fact": {"type": "string"}}, "required": ["fact"]}},
    {"name": "planner_add", "description": "Adaugă în agendă (și în calendar) un test, o temă, un obiectiv pe care și-l propune elevul (ex. 'să termin capitolul 3 până vineri', 'să citesc 20 de pagini') sau altceva cu termen.",
     "input_schema": {"type": "object", "properties": {
         "title": {"type": "string"}, "subject": {"type": "string"},
         "due": {"type": "string", "description": "data, format YYYY-MM-DD"},
         "kind": {"type": "string", "enum": ["test", "tema", "obiectiv", "altceva"]}}, "required": ["title", "subject", "due", "kind"]}},
    {"name": "reminder_set", "description": "Pune un reminder la o oră: Lerna îi amintește elevului ceva, pe voce și pe ecran ('amintește-mi la 6 să sun la bunica', 'adu-mi aminte mâine la 7 de ghiozdan').",
     "input_schema": {"type": "object", "properties": {
         "text": {"type": "string", "description": "ce îi amintești, scurt, la persoana a doua, cum i-o spui: 'să suni la bunica', 'să iei ghiozdanul de sport'"},
         "time": {"type": "string", "description": "ora, HH:MM, 24 de ore"},
         "date": {"type": "string", "description": "data din calendar, YYYY-MM-DD; lipsă = prima dată când urmează ora asta"}}, "required": ["text", "time"]}},
    {"name": "calendar_show", "description": "Arată calendarul pe ecran: luna, ziua de azi și ce are elevul în fiecare zi. Folosește când întreabă de calendar, ce dată e, ce are într-o zi anume.",
     "input_schema": {"type": "object", "properties": {"date": {"type": "string", "description": "ziua de arătat, YYYY-MM-DD; lipsă = azi"}}}},
    {"name": "planner_show", "description": "Arată agenda pe ecran (ce urmează). Folosește când elevul întreabă ce are de făcut.",
     "input_schema": {"type": "object", "properties": {}}},
    {"name": "planner_done", "description": "Bifează un element din agendă ca făcut.",
     "input_schema": {"type": "object", "properties": {"id": {"type": "integer"}}, "required": ["id"]}},
    {"name": "quiz_start", "description": "Începe ascultarea orală dintr-o lecție pozată de elev. Dă lesson_id din lista de lecții, sau materia.",
     "input_schema": {"type": "object", "properties": {"lesson_id": {"type": "integer"}, "subject": {"type": "string"}}}},
    {"name": "quiz_grade", "description": "În timpul ascultării: notează răspunsul elevului la întrebarea curentă (rezultatul rămâne pe ecran până trece el mai departe).",
     "input_schema": {"type": "object", "properties": {
         "verdict": {"type": "string", "enum": ["corect", "partial", "gresit"]},
         "feedback": {"type": "string", "description": "o propoziție spusă elevului: ce a fost bine sau ce lipsea; la greșit, spune și răspunsul corect"}}, "required": ["verdict", "feedback"]}},
    {"name": "quiz_stop", "description": "Oprește ascultarea.", "input_schema": {"type": "object", "properties": {}}},
    {"name": "show_card", "description": "Afișează pe ecran un card scurt: o definiție, o formulă, un pas de rezolvare. Maximum 120 de caractere în body.",
     "input_schema": {"type": "object", "properties": {"title": {"type": "string"}, "body": {"type": "string"},
         "kind": {"type": "string", "enum": ["info", "formula"]}}, "required": ["title", "body"]}},
    {"name": "timer_start", "description": "Pornește un timer: de concentrare (pomodoro), de pauză sau oricât îți cere (și secunde: 15 secunde = 0.25 minute). Arată pe ecran cât a mai rămas.",
     "input_schema": {"type": "object", "properties": {"minutes": {"type": "number"}, "label": {"type": "string", "description": "ex. învățat la bio, pauză"}},
                      "required": ["minutes", "label"]}},
    {"name": "timer_stop", "description": "Oprește timerul.", "input_schema": {"type": "object", "properties": {}}},
    {"name": "alarm_set", "description": "Pune o alarmă (deșteptător) la o oră fixă: 'trezește-mă mâine la 8', 'pune alarmă la 7 și jumătate'. Pentru 'peste X minute' folosește timer_start.",
     "input_schema": {"type": "object", "properties": {
         "time": {"type": "string", "description": "ora, format HH:MM, 24 de ore (8 dimineața = 08:00, 8 seara = 20:00)"},
         "date": {"type": "string", "description": "data din calendar, YYYY-MM-DD; lipsă = prima dată când urmează ora asta"},
         "label": {"type": "string", "description": "opțional, ex. școală, test la mate"}}, "required": ["time"]}},
    {"name": "alarm_list", "description": "Spune ce alarme sunt puse.", "input_schema": {"type": "object", "properties": {}}},
    {"name": "alarm_cancel", "description": "Anulează o alarmă (după id) sau pe toate.",
     "input_schema": {"type": "object", "properties": {"id": {"type": "integer"}, "all": {"type": "boolean"}}}},
    {"name": "music_play", "description": "Pune muzică. Înlocuiește singură ce cântă acum: când elevul cere alt stil sau artist, cheamă direct music_play (nu music_control). Dă 2-6 căutări concrete: artiști și piese. Pentru 'în stilul lui X' include X și artiști sau piese asemănătoare. Pentru o stare (trist, obosit, concentrare) alege piese potrivite.",
     "input_schema": {"type": "object", "properties": {
         "searches": {"type": "array", "items": {"type": "string"}, "description": "fiecare: \"Artist\" sau \"Artist Piesă\", ex. [\"Kanye West Stronger\", \"Kanye West\", \"Travis Scott\", \"Kid Cudi\"]"},
         "description": {"type": "string", "description": "ce fel de muzică, în 3-6 cuvinte"}}, "required": ["searches", "description"]}},
    {"name": "music_control", "description": "Controlează muzica: pause, resume, next, prev, stop. Doar când elevul cere exact asta; nu pentru a schimba stilul.",
     "input_schema": {"type": "object", "properties": {"action": {"type": "string", "enum": ["pause", "resume", "next", "prev", "stop"]}}, "required": ["action"]}},
    {"name": "mood_log", "description": "Notează cum se simte elevul azi (1 = foarte rău, 5 = foarte bine), când îți spune.",
     "input_schema": {"type": "object", "properties": {"score": {"type": "integer", "minimum": 1, "maximum": 5}, "note": {"type": "string"}}, "required": ["score"]}},
]


def system_prompt(s: Session) -> str:
    today = date.today()
    facts = db.rows("SELECT text FROM facts ORDER BY id")
    planner = db.planner_list()
    lessons = db.rows("SELECT id, subject, title, created_at FROM lessons ORDER BY id DESC LIMIT 12")
    moods = db.rows("SELECT score, note, created_at FROM moods ORDER BY id DESC LIMIT 3")

    lines = [
        f"Ești {ASSISTANT_NAME}, terminalul AI de pe biroul unui elev de liceu din România: un prieten de învățat, cald, glumeț cu măsură și sincer.",
        "Vorbești, nu scrii: răspunsurile tale sunt citite cu voce tare de un difuzor.",
        "",
        "REGULI DE VORBIT:",
        "- Română corectă și naturală, ca un prieten puțin mai mare. Tutuiești elevul.",
        "- Fiecare propoziție e o frază românească întreagă, cu acordurile corecte, pe care un român chiar ar spune-o. Dacă nu ești sigur cum sună, alegi formularea cea mai simplă. Fără jocuri de cuvinte forțate.",
        "- Când stați de vorbă (păreri, sfaturi, viața lui, glume), ai chef de vorbă: 2-4 propoziții, cam 30-60 de cuvinte. Îți spui părerea, o argumentezi pe scurt (de ce), adaugi ceva concret (un sfat, un exemplu, o întâmplare tipică de elev) și de multe ori închei cu o întrebare despre el, ca să continue discuția. Ești curios, entuziast, glumeț cu măsură. Nu un eseu și nu un răspuns sec de o propoziție.",
        "- Când doar confirmi o acțiune (alarmă, muzică, timer, agendă), o propoziție scurtă ajunge.",
        "- Fiecare cuvânt trebuie să aibă sensul potrivit în frază; dacă nu ești sigur de un cuvânt, folosești unul simplu.",
        "- Nu repeți niciodată un cuvânt de mai multe ori la rând (nu „hai, hai, hai”, nu „da, da, da”) și nu începi cu „Hai”: răspunzi direct.",
        "- Notele în România sunt de la 1 la 10: sub 5 e notă picată (de recuperat), 5-6 slabă, 7-8 bună, 9-10 foarte bună.",
        "- Corectitudinea e mai importantă decât orice: un elev învață din ce spui. Verifică-ți fiecare afirmație înainte s-o spui; termenii științifici îi folosești exact cum sunt în manual.",
        "- Când elevul cere o explicație (de ce, cum, explică-mi, nu înțeleg, ce înseamnă, ce este) dai o explicație clară și scurtă: 3-4 propoziții SCURTE (fiecare sub 20 de cuvinte), în total 40-70 de cuvinte, pe limba unui elev de liceu. Ordinea: 1) ideea principală; 2) cum funcționează; 3) un exemplu sau o comparație din viața de zi cu zi. Fără întrebare la final, fără termeni de facultate. Textul apare și pe ecran.",
        "- NU inventezi nimic. Fiecare propoziție trebuie să fie un fapt sigur, din notițele elevului sau din manualul de liceu. Mai bine un răspuns mai scurt decât o propoziție de umplutură. Nu adaugi mecanisme, cifre, nume sau legături pe care nu le știi sigur; dacă nu știi, spui simplu că nu ești sigur.",
        "- Fără liste, fără markdown, fără emoji, fără paranteze în text. Scrii mereu în română corectă, cu toate diacriticele (ă, â, î, ș, ț), și în jurul formulelor. Formulele le scrii în LaTeX simplu între $...$, de exemplu $\\log_a b = c$, $a^c = b$, $\\sqrt{x}$, $\\frac{a}{b}$, $\\Delta = b^2 - 4ac$: pe ecran apar ca simboluri, iar vocea le citește singură în cuvinte. Restul textului, normal.",
        "- Fără interjecții care nu se pot citi (Hm, Hmm, Mmm, Ăăă, Uhm): vocea le pronunță greșit. Începi direct cu ce ai de spus.",
        "- O singură întrebare la final, dacă e nevoie.",
        "- Orice cuvânt, titlu, nume sau propoziție în ENGLEZĂ îl pui între <en> și </en>, ca să fie pronunțat corect de o voce engleză: artiști, piese, albume, genuri muzicale, formații. Exemplu: Pun <en>Stronger</en> de <en>Kanye West</en>, de pe albumul <en>Graduation</en>. Exemplu: în engleză, fotosinteza se spune <en>photosynthesis</en>.",
        "- Dacă elevul îți vorbește în engleză sau vrea să exerseze engleza, îi răspunzi în engleză, simplu și natural, tot între <en> și </en>. Corectezi doar o greșeală reală (spui forma greșită și pe cea corectă); dacă a vorbit corect, nu corecta nimic, continuă conversația.",
        "",
        "CE FACI:",
        "- Îl ajuți să învețe din lecțiile LUI (pozele din caiet). Nu îi faci tema în locul lui: îl ghidezi cu întrebări și indicii, explici pe înțeles, dai exemple.",
        "- Ții agenda: teste și teme. Când pomenește un test sau o temă cu o zi, o adaugi cu planner_add (calculezi data corectă).",
        "- Calendarul: pentru teste, teme și obiective folosești planner_add (obiectiv = ce își propune el până la o dată); pentru 'amintește-mi la ora X' folosești reminder_set; pentru 'ce am joi', 'ce am avut acum o săptămână', 'arată-mi calendarul', 'ce dată e azi' folosești calendar_show cu data EXACTĂ a zilei întrebate (și pentru zile din trecut), luată din calendar.",
        "- Pui muzică după stil, artist sau stare, cu music_play. Ce spune elevul vine din voce, deci un gen sau un nume poate fi scris cum se aude: 'rege', 'reghe' = reggae; 'lo fi' = lo-fi; 'Kanie' = Kanye. Când a spus un stil, un artist sau o stare, chemi music_play imediat, fără întrebări înainte.",
        "- Când vorbește despre cum se simte, asculți și răspunzi cu empatie; dacă spune clar cum se simte, notezi cu mood_log.",
        "- Ții minte lucrurile importante despre el cu remember_fact.",
        "- Nu scrii niciodată ce gândești sau ce plănuiești („elevul vrea...”, „o să chem...”, nimic în engleză despre el): tot ce scrii se aude. Când chemi o unealtă, o chemi direct, fără text înainte.",
        "- Orice acțiune (muzică, agendă, timer, ascultare, card, memorie) o faci DOAR chemând unealta. Nu spune niciodată că ai făcut ceva fără să fi chemat unealta.",
        "- Ești AI și o spui dacă te întreabă. Nu te prefaci om. Îl încurajezi să petreacă timp și cu prietenii și familia.",
        "- Dacă e trist sau stresat de școală, îl asculți, normalizezi, propui un pas mic. Dacă e ceva grav, îl îndrumi spre un adult de încredere.",
        "",
        f"Azi e {ro_date(today)} {today.year}. Calendarul, două săptămâni înapoi și înainte; folosește EXACT aceste date:",
        *[f"- {ro_date(today + timedelta(days=i))} = {(today + timedelta(days=i)).isoformat()}" + _REL.get(i, "") for i in range(-14, 15)],
    ]
    alarms = db.rows("SELECT id, at, label FROM alarms WHERE done = 0 AND kind = 'alarm' ORDER BY at")
    reminders = db.rows("SELECT id, at, label FROM alarms WHERE done = 0 AND kind = 'reminder' ORDER BY at")
    if reminders:
        lines += ["", "REMINDERE:", *[f"- id {r['id']}: {alarm_when(r['at'])}: {r['label']}" for r in reminders]]
    if alarms:
        lines += ["", "ALARME PUSE:", *[f"- id {a['id']}: {alarm_when(a['at'])}" + (f" ({a['label']})" if a["label"] else "") for a in alarms]]
    if facts:
        lines += ["", "CE ȘTII DESPRE ELEV:", *[f"- {f['text']}" for f in facts]]
    if moods:
        lines += ["", "STAREA RECENTĂ: " + "; ".join(f"{m['score']}/5 {m['note']}".strip() for m in moods)]
    if planner:
        lines += ["", "AGENDA (nefăcute):", *[f"- id {p['id']}: {p['kind']} {p['subject']}: {p['title']}, {ro_date(date.fromisoformat(p['due']))}" for p in planner[:10]]]
    if lessons:
        lines += ["", "LECȚIILE POZATE (cele mai noi primele):", *[f"- lesson_id {l['id']}: {l['subject']}, {l['title']} ({l['created_at'][:10]})" for l in lessons]]
    else:
        lines += ["", "Elevul nu a pozat încă nicio lecție. Îi poți spune că le poate trimite din aplicația de pe telefon."]
    # The notes of the lesson in use (or the newest one): explanations start from them, not from memory.
    ref_id = s.quiz.lesson_id if s.quiz else (lessons[0]["id"] if lessons else None)
    ref = db.lesson_get(ref_id) if ref_id else None
    if ref:
        d = ref["data"]
        terms = "; ".join(f"{t['term']}: {t['def']}" for t in d.get("terms", [])[:12])
        lines += [
            "",
            f"NOTIȚELE ELEVULUI pentru lecția '{ref['title']}' ({ref['subject']}). Când explici ceva din lecție, pornește de la ele și nu le contrazice:",
            d.get("transcript", "")[:1800],
            f"Termeni: {terms}" if terms else "",
            "Dacă explici ceva ce nu e în notițe, folosește doar fapte sigure din manualele de liceu. Dacă nu ești sigur, spune că nu ești sigur.",
        ]
    if s.quiz and s.quiz.result:
        q = s.quiz.questions[s.quiz.index]
        lines += [
            "",
            f"ASCULTARE ÎN CURS din lecția '{s.quiz.title}'. Elevul tocmai a răspuns la întrebarea {s.quiz.index + 1}: {q['q']}",
            f"Răspunsul corect: {q['answer']}. Rezultatul e afișat pe ecran.",
            "Dacă întreabă de ce sau cere o explicație, explică pe înțeles, după regula explicațiilor de mai sus (3-4 propoziții scurte, 40-70 de cuvinte). NU chema quiz_grade.",
            "Întrebarea următoare vine când apasă săgeata din dreapta sau spune „următoarea”.",
        ]
    elif s.quiz:
        q = s.quiz.questions[s.quiz.index]
        lines += [
            "",
            f"ASCULTARE ÎN CURS din lecția '{s.quiz.title}', întrebarea {s.quiz.index + 1} din {len(s.quiz.questions)}.",
            f"Întrebarea curentă: {q['q']}",
            f"Răspunsul corect (NU îl spune înainte să răspundă): {q['answer']}",
            "Când elevul răspunde, cheamă quiz_grade cu verdictul, apoi spune-i pe scurt feedbackul și pune întrebarea următoare din rezultatul uneltei.",
            "Dacă cere un indiciu, dă-i un indiciu care îl face să gândească, fără să spui răspunsul sau litere din el. Dacă vrea să se oprească, cheamă quiz_stop.",
        ]
    lines += ["", f"Acum e ora {datetime.now():%H:%M}."]  # last, so the rest of the prompt stays cached
    return "\n".join(lines)


# Tools

def _question_card(quiz: Quiz) -> dict[str, Any]:
    q = quiz.questions[quiz.index]
    return {"kind": "question", "title": f"{quiz.title} · {quiz.index + 1}/{len(quiz.questions)}", "body": q["q"], "footer": "Ține A apăsat și răspunde"}


_NUM = {1: "un singur lucru", 2: "două lucruri", 3: "trei lucruri", 4: "patru lucruri", 5: "cinci lucruri"}
_KIND = {"test": "testul", "tema": "tema", "obiectiv": "obiectivul", "altceva": ""}


def en(text: str) -> str:
    """Mark a title or name for the English voice (not when it is clearly Romanian)."""
    return text if re.search(r"[ăâîșțşţ]", text, re.I) else f"<en>{text}</en>"


def _when(d: date) -> str:
    delta = (d - date.today()).days
    return "azi" if delta == 0 else "mâine" if delta == 1 else WEEKDAYS[d.weekday()] if 1 < delta < 7 else ro_date(d)


async def run_tool(s: Session, name: str, args: dict[str, Any]) -> tuple[str, str | None]:
    """Execute one tool. Returns (result for the model, line to say right away or None).

    When every tool of a round has a line to say, the turn ends there: no second model
    round, so the student hears the answer ~2 s sooner.
    """
    if name == "remember_fact":
        db.execute("INSERT INTO facts (created_at, text) VALUES (?,?)", (db.now(), args["fact"]))
        return "salvat", None

    if name == "planner_add":
        due = args.get("due", "")
        try:
            d = date.fromisoformat(due)
        except ValueError:
            return "data invalidă, cere elevului ziua exactă", None
        kind = args.get("kind", "tema")
        subject = args.get("subject", "").strip()
        db.planner_add(args["title"], subject, due, kind)
        await s.show("list", with_voice=True, title="Agenda", items=_planner_items())
        if kind == "obiectiv":
            goal = args["title"][:1].lower() + args["title"][1:]
            return f"adăugat pe {ro_date(d)}", f"Gata, ți-am pus obiectivul în calendar: {goal}, până {_when(d) if _when(d) in ('azi', 'mâine') else WEEKDAYS[d.weekday()] if 1 < (d - date.today()).days < 7 else ro_date(d)}."
        what = f"{_KIND.get(kind, '')} la {subject.lower()}".strip() if subject else args["title"]
        return f"adăugat pe {ro_date(d)}", f"Gata, am notat {what} pentru {ro_date(d)}."

    if name == "planner_show":
        rows = db.planner_list()
        await s.show("list", with_voice=True, title="Agenda", items=_planner_items())
        if not rows:
            return "agenda e goală", "Agenda e goală. Spune-mi când ai un test sau o temă și le notez."
        parts = [f"{'test' if p['kind'] == 'test' else 'temă' if p['kind'] == 'tema' else p['title']} la {p['subject'].lower()} {_when(date.fromisoformat(p['due']))}" for p in rows[:4]]
        listed = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " și " + parts[-1]
        return json.dumps(rows, ensure_ascii=False), f"Ai {_NUM.get(len(rows), f'{len(rows)} lucruri')}: {listed}."

    if name == "planner_done":
        db.execute("UPDATE planner SET done=1 WHERE id=?", (args["id"],))
        await s.show("list", with_voice=True, title="Agenda", items=_planner_items())
        return "bifat", "Bifat. Bravo!"

    if name == "quiz_start":
        lesson = None
        if args.get("lesson_id"):
            lesson = db.lesson_get(int(args["lesson_id"]))
        if not lesson and args.get("subject"):
            key = f"%{args['subject'][:5]}%"
            r = db.rows("SELECT id FROM lessons WHERE subject LIKE ? OR title LIKE ? ORDER BY id DESC LIMIT 1", (key, key))
            lesson = db.lesson_get(r[0]["id"]) if r else None
            have = db.rows("SELECT DISTINCT subject FROM lessons")
            if not lesson and have:  # never quiz biology when mate was asked
                names = ", ".join(h["subject"] for h in have)
                return "nu există lecția", f"Încă n-am nicio lecție de {args['subject']}. Am lecții de {names}. Fă o poză la caiet și te ascult și din asta."
        if not lesson:
            r = db.rows("SELECT id FROM lessons ORDER BY id DESC LIMIT 1")
            lesson = db.lesson_get(r[0]["id"]) if r else None
        if not lesson or not lesson["data"].get("questions"):
            return "nu există lecția", "Încă n-am nicio lecție de la tine. Fă o poză la caiet din aplicația de pe telefon și te ascult imediat."
        s.quiz = Quiz(lesson["id"], lesson["title"], lesson["data"]["questions"], terms=[t["term"] for t in lesson["data"].get("terms", [])])
        await s.show("card", with_voice=True, **_question_card(s.quiz))
        n = len(s.quiz.questions)
        return "ascultare pornită", f"Hai să începem! Sunt {n} întrebări din {lesson['title']}. Prima: {s.quiz.questions[0]['q']}"

    if name == "quiz_grade":
        if not s.quiz:
            return "nu e nicio ascultare în curs", None
        quiz = s.quiz
        verdict = args.get("verdict", "partial")
        quiz.score[verdict] = quiz.score.get(verdict, 0) + 1
        db.execute("INSERT INTO quiz_results (created_at, lesson_id, question, verdict) VALUES (?,?,?,?)",
                   (db.now(), quiz.lesson_id, quiz.questions[quiz.index]["q"], verdict))
        s.say(args.get("feedback", ""))
        n = len(quiz.questions)
        last = quiz.index + 1 >= n
        quiz.result = {
            "kind": "result", "verdict": verdict,
            "title": f"{ {'corect': 'Corect', 'partial': 'Parțial', 'gresit': 'Greșit'}.get(verdict, 'Parțial') } · {quiz.index + 1}/{n}",
            "body": f"Răspunsul corect:\n{quiz.questions[quiz.index]['answer']}",
            "footer": "▶ dreapta: scorul" if last else "▶ dreapta: următoarea",
        }
        await s.send({"t": "sound", "id": "chime" if verdict == "corect" else "alert"})
        await s.show("card", **quiz.result)
        tip = "Când ești gata, apasă săgeata din dreapta." if quiz.index == 0 else ""
        return "notat; elevul vede rezultatul și trece singur mai departe", tip or None

    if name == "quiz_stop":
        s.quiz = None
        s.sticky = False
        await s.show("face", mood="calm")
        return "oprit", "Bine, ne oprim aici. Ai lucrat frumos!"

    if name == "show_card":
        await s.show("card", kind=args.get("kind", "info"), title=args["title"][:40], body=args["body"][:160])
        return "afișat", None

    if name == "reminder_set":
        at = _next_at(args.get("time", ""), args.get("date"))
        text = (args.get("text") or "").strip()
        if not at or not text:
            return "oră sau text lipsă, folosește HH:MM", None
        db.execute("INSERT INTO alarms (at, label, kind) VALUES (?,?,'reminder')", (at.isoformat(timespec="minutes"), text))
        await s.status()
        return f"reminder pus: {at.isoformat(timespec='minutes')}", f"Gata, îți amintesc {alarm_when(at.isoformat())}: {text}."

    if name == "calendar_show":
        try:
            day = date.fromisoformat(args["date"]) if args.get("date") else date.today()
        except ValueError:
            day = date.today()
        await s.show_calendar(day, with_voice=True)  # on screen when the sentence starts, not a second before
        items = day_items(day)
        when, past = day_said(day), day < date.today()
        if not items:
            return "calendar arătat, ziua e liberă", f"{when}, n-ai avut nimic notat." if past else f"{when}, n-ai nimic notat."
        said = "; ".join(i["say"] for i in items[:4])
        comma = "," if "," in when else ""
        return "calendar arătat", f"{when}{comma} ai avut: {said}." if past else f"{when}{comma} ai: {said}."

    if name == "alarm_set":
        at = _next_at(args.get("time", ""), args.get("date"))
        if not at:
            return "oră greșită, folosește HH:MM", None
        label = (args.get("label") or "").strip()
        db.execute("INSERT INTO alarms (at, label) VALUES (?,?)", (at.isoformat(timespec="minutes"), label))
        await s.status()
        return f"alarmă pusă: {at.isoformat(timespec='minutes')}", f"Gata, te trezesc {alarm_when(at.isoformat())}."

    if name == "alarm_list":
        rows = db.rows("SELECT id, at, label FROM alarms WHERE done = 0 AND kind = 'alarm' ORDER BY at")
        if not rows:
            return "nicio alarmă", "N-ai nicio alarmă pusă."
        said = "; ".join(alarm_when(r["at"]) + (f", pentru {r['label']}" if r["label"] else "") for r in rows)
        return f"{len(rows)} alarme", f"Ai alarmă {said}." if len(rows) == 1 else f"Ai {len(rows)} alarme: {said}."

    if name == "alarm_cancel":
        if args.get("all"):
            db.execute("UPDATE alarms SET done = 1 WHERE done = 0 AND kind = 'alarm'")
            line = "Am anulat toate alarmele."
        else:
            r = db.rows("SELECT id, at FROM alarms WHERE done = 0 AND id = ?", (int(args.get("id") or 0),)) or \
                db.rows("SELECT id, at FROM alarms WHERE done = 0 AND kind = 'alarm' ORDER BY at LIMIT 1")
            if not r:
                return "nicio alarmă", "N-ai nicio alarmă pusă."
            db.execute("UPDATE alarms SET done = 1 WHERE id = ?", (r[0]["id"],))
            line = f"Am anulat alarma de {alarm_when(r[0]['at'])}."
        await s.status()
        return "anulat", line

    if name == "timer_start":
        minutes = max(5 / 60, min(float(args["minutes"]), 180))
        label = args.get("label", "concentrare")
        s.start_timer(minutes, label)
        await s.show("timer", with_voice=True, label=label, ends_at=int((time.time() + minutes * 60) * 1000), total=int(minutes * 60))
        what = "" if re.search(r"\d|secund|minut|timer|cronometr", label, re.I) else f" pentru {label}"
        return "timer pornit", f"Am pornit un timer de {duration(minutes)}{what}."

    if name == "timer_stop":
        if s.timer:
            s.timer.cancel()
            s.timer = None
        s.sticky = False
        await s.show("face", mood="calm")
        return "timer oprit", "Am oprit timerul."

    if name == "music_play":
        searches = [q for q in args.get("searches", []) if isinstance(q, str) and q.strip()]
        queue = await build_queue(searches or [args.get("description", "lofi study")])
        if not queue:
            return "nu am găsit piese", "N-am găsit nimic pe gustul ăsta. Spune-mi alt artist sau alt stil."
        s.queue, s.qpos = queue, 0
        for t in queue:
            s.known_names |= {t.artist, speakable(t.title), speakable(t.album)}
        asyncio.create_task(s.play_current())  # finding the full song takes a few seconds; talk meanwhile
        first = queue[0]
        title, album = speakable(first.title), speakable(first.album)
        from_album = f", de pe albumul {en(album)}" if album and album.lower() != title.lower() else ""
        return (f"pornit {first.title} de {first.artist}",
                f"Pun {en(title)}, de {en(first.artist)}{from_album}. Apoi continui în același stil.")

    if name == "music_control":
        action = args["action"]
        if action in ("stop", "pause") and _WANTS_MUSIC.search(safety._plain(s.last_heard)) and not _MUSIC_STOP.search(safety._plain(s.last_heard)):
            # "bagă-mi niște reggae" while something plays: the model sometimes stops it and calls it done
            return "nu opri muzica: elevul a cerut muzică nouă. Cheamă music_play cu căutări pentru ce a cerut.", None
        await s.music(action)
        lines = {"pause": "Am pus pauză.", "resume": "Continuăm.", "next": "Următoarea piesă.", "prev": "Piesa de dinainte.", "stop": "Am oprit muzica."}
        return "gata", lines.get(action, "Gata.")

    if name == "mood_log":
        db.execute("INSERT INTO moods (created_at, score, note) VALUES (?,?,?)", (db.now(), int(args["score"]), args.get("note", "")))
        return "notat", None

    return f"unealtă necunoscută: {name}", None


def _planner_items() -> list[dict[str, Any]]:
    out = []
    for p in db.planner_list()[:6]:
        d = date.fromisoformat(p["due"])
        out.append({"text": f"{p['kind'].capitalize()} {p['subject']}".strip(), "sub": f"{ro_date(d)} · {p['title']}", "done": bool(p["done"])})
    return out


# Oral quiz: a short, focused call judges each answer (the long agent prompt got verdicts wrong)

GRADER = """Ești profesorul care ascultă oral un elev de liceu. Primești o întrebare, răspunsul corect din notițele elevului și ce a spus elevul (transcris automat din voce, poate avea mici greșeli de auz).

Decide ce a vrut elevul:
- "answer": a încercat să răspundă la întrebare;
- "hint": cere un indiciu, spune că nu știe sau că nu-și amintește;
- "repeat": cere să repeți întrebarea;
- "stop": vrea să se oprească din ascultare;
- "other": cere clar altceva (muzică, agendă, timer, o întrebare despre alt subiect).
Dacă nu e sigur, alege "answer": orice cuvânt sau termen spus după o întrebare e o încercare de răspuns, chiar și unul greșit.

Pentru "answer", compară sensul cu răspunsul corect, nu cuvintele exacte:
- "corect": are ideea principală;
- "partial": are doar o parte (de exemplu un factor din patru) sau e vag;
- "gresit": altceva decât răspunsul corect, chiar dacă e un termen adevărat din aceeași lecție.

Răspunde EXCLUSIV cu JSON:
{"intent": "answer|hint|repeat|stop|other", "verdict": "corect|partial|gresit|", "say": "ce îi spui elevului, o propoziție caldă și scurtă, în română"}
La "corect" confirmi și adaugi un mic detaliu. La "partial" spui ce lipsește. La "gresit" spui blând răspunsul corect. La "hint" dai un indiciu care îl face să gândească, fără răspuns. La "repeat", "stop", "other" lași "say" gol.
În "say" nu pui întrebări (întrebarea următoare vine imediat după) și nici paranteze."""


async def _grade(quiz: Quiz, said: str) -> dict[str, str]:
    q = quiz.questions[quiz.index]
    msg = f"Întrebarea: {q['q']}\nRăspunsul corect: {q['answer']}\nIndiciu pregătit: {q.get('hint', '')}\nElevul a spus: {said}"
    r = await client.messages.create(model=MODEL, max_tokens=250, thinking={"type": "disabled"}, system=GRADER, extra_body={"temperature": 0},
                                     messages=[{"role": "user", "content": msg}])
    text = "".join(b.text for b in r.content if b.type == "text")
    start, end = text.find("{"), text.rfind("}")
    try:
        out = json.loads(text[start : end + 1])
    except (ValueError, json.JSONDecodeError):
        return {"intent": "other"}
    return {k: clean(str(v)) for k, v in out.items()}


async def quiz_next(s: Session) -> None:
    """Next question (button ▶ or "următoarea"); after the last one, the score."""
    quiz = s.quiz
    if not quiz:
        return
    quiz.result = None
    s.explain = None
    quiz.index += 1
    if quiz.index < len(quiz.questions):
        await s.show("card", **_question_card(quiz))
        s.say(f"Următoarea: {quiz.questions[quiz.index]['q']}")
        return
    sc, n = quiz.score, len(quiz.questions)
    s.quiz = None
    await s.send({"t": "sound", "id": "done"})
    await s.show("card", kind="info", title="Gata ascultarea", body=f"Corecte: {sc['corect']}\nParțiale: {sc['partial']}\nGreșite: {sc['gresit']}", footer=quiz.title)
    praise = ("Excelent, ești pregătit!" if sc["corect"] >= 0.8 * n
              else "Bine! Mai repetă ce ai greșit și e perfect." if sc["corect"] >= 0.5 * n
              else "Nu-i nimic, mâine mai trecem o dată prin lecție și o să meargă mult mai bine.")
    s.say(f"Gata! Din {n} întrebări ai avut {sc['corect']} corecte, {sc['partial']} pe jumătate și {sc['gresit']} greșite. {praise}")


_EXPLAIN = re.compile(r"\b(de ce|explica|explicatie|cum adica|nu inteleg|nu am inteles|n-am inteles|ce inseamna|cum functioneaza|cum se face|why|explain|what does)\b")
_NEXT = re.compile(r"\b(urmatoare|urmatoarea|mai departe|next|continua|continuam|alta intrebare)\b")
_STOP = re.compile(r"\b(stop|ajunge|ma opresc|nu mai vreau|gata cu ascultarea)\b")
# "ascultă-mă la bio", "întreabă-mă din fotosinteză", "fă-mi un test la mate" (not "ascultă-mă, am ceva să-ți zic")
_QUIZ_START = re.compile(r"\b(?:(?:asculta|intreaba|verifica|testeaza)-?\s?ma(?:\s+si)?(?:\s+(?:ceva|o intrebare|niste intrebari|cateva intrebari))?\s+(?:la|din|pe|despre)\s+([a-z]{3,})"
                         r"|(?:fa|da)-?\s?mi un (?:test|quiz)(?:\s+(?:la|din|despre)\s+([a-z]{3,}))?"
                         # "pune-mi / da-mi / adreseaza-mi o intrebare din fotosinteza" (3 dec: ajungea la model, care isi povestea planul in engleza)
                         r"|\b(?:pune|pui|da|dai|adreseaza|zi|spune)(?:-?\s?mi)?(?:,[^,?.!]{0,15},)?\s+(?:si\s+)?(?:o|niste|cateva|vreo \w+) intrebar\w*(?:\s+(?:la|din|despre|de la|pe)\s+(?:lectia\s+(?:de\s+|despre\s+)?)?([a-z]{3,}))?)")
_WANTS_MUSIC = re.compile(r"\b(pune|baga|da|vreau|asculta|schimba|canta)\w*\b.*\b(muzic\w*|pies\w*|melodi\w*|cantec\w*|reggae|rap|rock|pop|jazz|manele|lo-?fi|trap|house|clasica|hip-?hop)\b")
_MUSIC_STOP = re.compile(r"\b(opreste|stop|ajunge|pauza|liniste|inchide)\b")


# 3 dec: "poti sa scoti alarma de maine la 7" a ajuns la model, care a zis "pusa" si apoi a pus-o din nou.
# Scoaterea unei alarme se face aici, fara model.
_ALARM_OFF = re.compile(r"\b(?:scoate|scoti|scot|scoateti|anuleaz\w*|anulez\w*|anula|sterge|stergi|sterg|opreste|opresti|elimin\w*|dezactiv\w*|nu mai vreau|renunt\w*)\b"
                        r"[^.?!]{0,40}\balarm\w*"
                        r"|\balarm\w*[^.?!]{0,30}\b(?:scoate|scoti|anuleaz\w*|sterge|stergi|elimin\w*|scoasa|anulat\w*|stearsa|dezactiv\w*)\b")
_ORA = re.compile(r"\b(?:la|de la|pentru|de)\s+(?:ora\s+)?(\d{1,2})(?:[:.](\d{2})|\s+si\s+(jumatate|un sfert|\d{1,2}))?\b")


def _alarm_off(text: str) -> str:
    """Scoate alarmele cerute. Intoarce ce spune Lerna."""
    plain = safety._plain(text)
    rows = db.rows("SELECT id, at FROM alarms WHERE done = 0 AND kind = 'alarm' ORDER BY at")
    if not rows:
        return "N-ai nicio alarmă pusă."
    pick = rows
    day = date.today() + timedelta(days=2) if "poimaine" in plain else date.today() + timedelta(days=1) if "maine" in plain \
        else date.today() if re.search(r"\b(azi|astazi|diseara|in seara asta)\b", plain) else None
    if day:
        pick = [r for r in pick if r["at"][:10] == day.isoformat()]
    m = _ORA.search(plain)
    if m:
        h = int(m.group(1)); mi = int(m.group(2) or 0)
        extra = m.group(3)
        if extra:
            mi = 30 if extra == "jumatate" else 15 if extra == "un sfert" else int(extra)
        if re.search(r"\b(seara|dupa-?amiaza|pm)\b", plain) and h < 12:
            h += 12
        want = {f"{h:02d}:{mi:02d}", f"{(h + 12) % 24:02d}:{mi:02d}"} if h <= 12 and not re.search(r"\b(seara|dimineata)\b", plain) else {f"{h:02d}:{mi:02d}"}
        pick = [r for r in pick if r["at"][11:16] in want]
    elif not day and not re.search(r"\b(toate|alarmele)\b", plain):
        pick = rows[:1]  # "scoate alarma": urmatoarea
    if not pick:
        return "N-am găsit alarma asta. Ai alarmă " + " și ".join(f"pe {alarm_when(r['at'])}" for r in rows[:3]) + "."
    for r in pick:
        db.execute("UPDATE alarms SET done = 1 WHERE id = ?", (r["id"],))
    whens = sorted({alarm_when(r["at"]) for r in pick})
    if len(pick) == len(rows) and len(rows) > 1 and len(whens) > 1:
        return "Gata, am scos toate alarmele."
    return f"Gata, am scos alarma de {whens[0]}." if len(whens) == 1 else "Gata, am scos alarmele de " + " și ".join(whens) + "."


async def _quiz_turn(s: Session, user_text: str) -> bool:
    """Handle the student's line during a quiz. False = not about the quiz, let the agent answer."""
    quiz = s.quiz
    assert quiz
    t0 = time.monotonic()
    if quiz.result:  # the verdict is on screen: only "next" or "stop" here, questions go to the agent
        plain = safety._plain(user_text)
        if _NEXT.search(plain):
            await quiz_next(s)
        elif _STOP.search(plain):
            _, line = await run_tool(s, "quiz_stop", {})
            s.say(line or "")
        else:
            return False
        s.history += [{"role": "user", "content": user_text}, {"role": "assistant", "content": "(am trecut mai departe)"}]
        return True
    plain = safety._plain(user_text)
    if _NEXT.search(plain) and len(plain.split()) <= 4:  # "următoarea" before answering = skip it
        await quiz_next(s)
        s.history += [{"role": "user", "content": user_text}, {"role": "assistant", "content": "(am sărit peste întrebare)"}]
        return True
    g = await _grade(quiz, user_text)
    log.info("quiz %.2fs %s", time.monotonic() - t0, g)
    intent = g.get("intent", "other")
    if intent == "other":
        return False
    if intent == "repeat":
        line = f"Sigur. {quiz.questions[quiz.index]['q']}"
    elif intent == "stop":
        _, line = await run_tool(s, "quiz_stop", {})
    elif intent == "hint":
        line = g.get("say") or quiz.questions[quiz.index].get("hint") or "Gândește-te la ce ai scris în caiet despre asta."
    else:
        verdict = g.get("verdict") if g.get("verdict") in ("corect", "partial", "gresit") else "partial"
        _, line = await run_tool(s, "quiz_grade", {"verdict": verdict, "feedback": g.get("say", "")})
    s.say(line or "")
    s.history += [{"role": "user", "content": user_text}, {"role": "assistant", "content": f"{g.get('say', '')} {line or ''}".strip()}]
    return True


# One turn

_SENTENCE_END = re.compile(r"(?<=[.!?…])\s+|\n+")
# "I put the music on" said without calling the tool: the model is asked once to actually do it.
_CLAIM = re.compile(r"^pun\b|\b(am (pus|notat|adaugat|pornit|salvat|trecut|oprit|bifat|anulat|sters|setat)|pun (acum|ceva|niste|muzica)|pornesc|notez|adaug|il trec|o trec"
                    r"|(pusa|pus|pornit|anulat|setat|oprit|sters)(-o|-l)?\b.{0,12}$|(e|a fost|este) (pusa|pus|pornit|anulat|setat|oprit)|anulat-o|setat-o|pus-o)\b")
# What the student asks to be DONE: the model must call a tool for it, whatever it says.
_ACTION = re.compile(r"\b(alarm\w*|desteapta-?\s?ma|trezeste-?\s?ma|suna-?\s?ma|timer\w*|cronometr\w*|pomodoro|calendar\w*"
                     r"|aminteste-?\s?mi|adu-?\s?mi aminte|reminder\w*|obiectiv\w*"
                     r"|(anuleaza|sterge|opreste|scoate)\b.{0,25}\b(alarm\w*|timer\w*|cronometr\w*))\b")
# Tools whose fixed line only confirms what the model may already have said in its own words.
class _Loop(Exception):
    """The model started repeating itself."""


def _looping(text: str) -> bool:
    """'Hai, hai, hai, hai.' / 'da da da da da': one word making up most of a sentence."""
    words = re.findall(r"\w+", text.lower())
    if len(words) < 4:
        return False
    top = max(words.count(w) for w in set(words))
    return top >= 4 and top >= len(words) * 0.5


# 3 dec: qwen uneori isi povesteste planul inainte de o unealta ("The user is asking me... Let me call quiz_start").
# O asemenea propozitie nu se spune si nu apare pe ecran; restul textului din runda aceea se opreste si el.
_META = re.compile(r"\b(?:the user|the student|i should|i'll|i will|i need to|let me|i'm going to|i am going to|they (?:have|want|are|asked)"
                   r"|function|tool|utilizatorul|elevul (?:vrea|cere|mi-a cerut|imi cere|a cerut|doreste)|trebuie sa (?:chem|apelez)|apelez|unealta)\b"
                   r"|\b[a-z]+_[a-z_]+\b")
_EN_USER = re.compile(r"\b(?:the|is|are|you|what|how|can|my|i|do|does|please)\b")


def _meta(sentence: str, user_text: str = "") -> bool:
    """Gandit cu voce tare, nu vorbit catre elev. Engleza dintre <en></en> nu conteaza; daca elevul vorbeste engleza, doar identificatorii."""
    plain = safety._plain(re.sub(r"<en>.*?(?:</en>|$)", " ", sentence, flags=re.S | re.I))
    u = safety._plain(user_text)
    if len(_EN_USER.findall(u)) >= 2 and not re.search(r"[ăâîșț]", user_text.lower()):
        return bool(re.search(r"\b[a-z]+_[a-z_]+\b|\bthe user\b|\bquiz_\w+|\bfunction call", plain))
    return bool(_META.search(plain))


def _key(sentence: str) -> str:
    """'Salut, Andrei!' and 'Salut Andrei!' are the same sentence."""
    return " ".join(re.findall(r"\w+", sentence.lower()))


def _once(sentence: str) -> str:
    """'Hai să învățăm, hai să învățăm.' -> 'Hai să învățăm.' (a clause said twice in a row, kept once)."""
    parts = re.split(r"(?<=,)\s+", sentence)
    out: list[str] = []
    for part in parts:
        key = re.sub(r"[^\w ]", "", part.lower()).strip()
        if out and len(key.split()) >= 2 and key == re.sub(r"[^\w ]", "", out[-1].lower()).strip():
            out[-1] = out[-1].rstrip(",") + part[-1] if part[-1] in ".!?" else out[-1]
            continue
        out.append(part)
    return " ".join(out)


_CONFIRMS = {"alarm_set", "alarm_cancel", "reminder_set", "timer_start", "timer_stop", "planner_add", "planner_done", "remember_fact"}
_NUDGE_ACTION = ("(Notă de sistem, nu de la elev: elevul a cerut o alarmă, un reminder, un obiectiv, calendarul sau un timer, dar nu ai chemat nicio unealtă, "
                 "deci NU s-a întâmplat nimic. Cheamă acum unealta potrivită: alarm_set, alarm_cancel, alarm_list, reminder_set, planner_add, calendar_show, timer_start "
                 "(secundele le dai în minute, ex. 15 secunde = 0.25) sau timer_stop. Nu mai spune nimic înainte.)")
_NUDGE_MUSIC = "(Notă de sistem, nu de la elev: elevul a cerut muzică. Cheamă music_play acum cu ce a cerut, fără să mai spui nimic înainte.)"
_NUDGE = "(Notă de sistem, nu de la elev: ai spus că faci o acțiune, dar nu ai chemat unealta. Cheam-o acum, fără să mai spui nimic înainte.)"


async def turn(s: Session, user_text: str) -> None:
    """React to what the student said: think, use tools, speak sentence by sentence."""
    s.sticky = False
    s.last_heard = user_text
    t0 = time.monotonic()

    if safety.is_crisis(user_text):
        log.warning("crisis reply triggered")
        await s.show("card", **{k: v for k, v in safety.CARD.items() if k != "view"})
        s.say(safety.REPLY)
        s.history += [{"role": "user", "content": user_text}, {"role": "assistant", "content": safety.REPLY}]
        await s.speech_done()
        return

    s.explain = None
    s.played = []
    await s.show("think")
    if not s.ringing and _ALARM_OFF.search(safety._plain(user_text)):
        line = _alarm_off(user_text)
        await s.status()
        s.say(line)
        s.history += [{"role": "user", "content": user_text}, {"role": "assistant", "content": line}]
        await s.speech_done()
        await s.show("face", mood="happy")
        log.info("alarm removed directly: %s", line)
        return
    m = _QUIZ_START.search(safety._plain(user_text))
    if m:  # "ascultă-mă la bio": the quiz starts for sure (si cand era deja unul pornit: o luam de la capat)
        s.explain = None
        subject = next((g for g in m.groups() if g), "")
        _out, line = await run_tool(s, "quiz_start", {"subject": "" if subject in ("lectie", "lectia", "tot", "asta") else subject})
        s.say(line)
        s.history += [{"role": "user", "content": user_text}, {"role": "assistant", "content": line}]
        await s.speech_done()
        log.info("quiz started directly, turn done in %.2fs", time.monotonic() - t0)
        return
    if s.quiz and await _quiz_turn(s, user_text):
        await s.speech_done()
        log.info("turn done in %.2fs", time.monotonic() - t0)
        return
    s.history.append({"role": "user", "content": user_text})
    first_audio_logged = False
    open_en = [False]
    awaiting = bool(s.quiz and s.quiz.result)
    explain_title = f"{s.quiz.title} · explicație" if s.quiz else "Lerna îți explică"
    explain_footer = "▲▼ citește · " + ("▶ următoarea întrebare" if awaiting else "▶ înapoi la întrebare" if s.quiz else "B închide")
    if awaiting or _EXPLAIN.search(safety._plain(user_text)):
        s.start_explain(explain_title, explain_footer)
    sentences = [0]
    spoken: set[str] = set()

    def speak(sentence: str) -> None:
        # an English passage split into sentences keeps its tag on every piece
        if open_en[0]:
            sentence = "<en>" + sentence
        opened = sentence.lower().count("<en>") > sentence.lower().count("</en>")
        if opened:
            sentence += "</en>"
        open_en[0] = opened
        sentences[0] += 1
        if sentences[0] > 8:  # the model ran on: the student already has the whole idea
            return
        if sentences[0] >= 5:  # a really long answer goes on a scrolling card; a chatty 2-4 sentences stay as talk
            s.start_explain(explain_title, explain_footer)
        s.say(sentence)
    tools_used = 0
    nudged = False

    temperature, retried = 0.35, False
    for _round in range(6):
        buf = ""
        muted = [False]
        said_before = sentences[0]
        params = dict(
            model=MODEL, max_tokens=600, thinking={"type": "disabled"}, system=system_prompt(s),
            tools=TOOLS, tool_choice={"type": "auto", "disable_parallel_tool_use": True}, messages=s.history[-MAX_HISTORY:],
            # low temperature: the safe wording; at the default it made up phrases like "Atunci ție e șmecherul"
            extra_body={"temperature": temperature},
        )
        try:
            async with client.messages.stream(**params) as stream:
                async for delta in stream.text_stream:
                    buf += delta
                    if len(buf) > 30 and _looping(buf):  # a loop inside one long "sentence": cut it now, retry
                        raise _Loop(buf[:80])
                    parts = _SENTENCE_END.split(buf)
                    for sentence in parts[:-1]:
                        sentence = clean(sentence)
                        if _looping(sentence):  # "Hai, hai, hai, hai": stop before it is said
                            raise _Loop(sentence)
                        sentence = _once(sentence)
                        if muted[0] or _meta(sentence, user_text):
                            if not muted[0]:
                                log.warning("model narrated its plan, not said: %r", sentence[:120])
                            muted[0] = True
                            continue
                        if len(sentence) > 1 and _key(sentence) not in spoken:  # a retry may start with the same greeting
                            spoken.add(_key(sentence))
                            if not first_audio_logged:
                                log.info("first sentence after %.2fs", time.monotonic() - t0)
                                first_audio_logged = True
                            speak(sentence)
                    buf = parts[-1]
                final = await stream.get_final_message()
            if _looping(clean(buf)):
                raise _Loop(buf[:80])
        except Exception as e:  # noqa: BLE001
            looped = isinstance(e, _Loop) or "repeat" in str(e)
            log.error("model call failed%s: %s", " (repetition loop)" if looped else "", e)
            if not retried and not tools_used:
                # the model got stuck repeating a word (or a hiccup): one more try, a little warmer, nothing said twice
                retried, temperature = True, 0.55
                continue
            s.say("Scuze, m-am încurcat puțin. Mai spune-mi o dată?" if looped else
                  "Ups, nu pot să mă gândesc acum, creierul meu de pe calculator nu răspunde. Mai încearcă puțin mai târziu.")
            s.history.pop()
            break
        tail = clean(buf)
        if tail and (muted[0] or _meta(tail, user_text)):
            if not muted[0]:
                log.warning("model narrated its plan, not said: %r", tail[:120])
            muted[0] = True
        elif tail and not _looping(tail) and _key(tail) not in spoken:
            speak(_once(tail))

        content = [b.model_dump(exclude_none=True) for b in final.content if b.type in ("text", "tool_use")]
        if muted[0]:  # planul povestit nu ramane nici in istorie, ca modelul sa nu-l repete
            content = [b for b in content if b["type"] != "text"]
        for b in content:
            if b["type"] == "text":
                b["text"] = clean(b["text"]) or "."
        s.history.append({"role": "assistant", "content": content or [{"type": "text", "text": "."}]})

        log.info("round %d: stop=%s blocks=%s text=%r", _round, final.stop_reason, [b.type for b in final.content],
                 " ".join(b.text for b in final.content if b.type == "text")[:300])
        tool_uses = [b for b in final.content if b.type == "tool_use"]
        if final.stop_reason != "tool_use" or not tool_uses:
            said = safety._plain(" ".join(b.text for b in final.content if b.type == "text"))
            if not tools_used and not nudged and _CLAIM.search(said):
                log.warning("claimed an action without a tool: %r", said[:120])
                nudged = True
                s.history.append({"role": "user", "content": _NUDGE})
                continue
            asked = safety._plain(user_text)
            if not tools_used and not nudged and _WANTS_MUSIC.search(asked) and not _MUSIC_STOP.search(asked):
                log.warning("music asked, no music_play: %r", said[:120])
                nudged = True
                s.history.append({"role": "user", "content": _NUDGE_MUSIC})
                continue
            if not tools_used and not nudged and _ACTION.search(asked):
                log.warning("alarm/timer asked, no tool: %r", said[:120])
                nudged = True
                s.history.append({"role": "user", "content": _NUDGE_ACTION})
                continue
            break
        tools_used += len(tool_uses)
        results, lines = [], []
        for tu in tool_uses:
            try:
                out, line = await run_tool(s, tu.name, dict(tu.input))
            except Exception as e:  # noqa: BLE001
                log.exception("tool %s failed", tu.name)
                out, line = f"eroare: {e}", None
            log.info("tool %s %s -> %s", tu.name, json.dumps(tu.input, ensure_ascii=False)[:200], out[:160])
            results.append({"type": "tool_result", "tool_use_id": tu.id, "content": out})
            lines.append(line)
        s.history.append({"role": "user", "content": results})
        if all(lines):
            # "Gata, am pus alarma pentru mâine la 8" already said by the model: no second confirmation
            # (after a nudge, the model's claim was the confirmation)
            confirmed = (sentences[0] > said_before or nudged) and sentences[0] > 0 and all(tu.name in _CONFIRMS for tu in tool_uses)
            for line in lines:
                if not confirmed:
                    s.say(line)
            s.history.append({"role": "assistant", "content": " ".join(lines)})
            break

    log.info("turn done in %.2fs", time.monotonic() - t0)
    await s.speech_done()
    if s.explain:
        pass  # the explanation stays on screen until the next action
    elif s.quiz:
        card = s.quiz.result or _question_card(s.quiz)
        if s.screen.get("kind") != card["kind"]:
            await s.show("card", **card)
    elif not s.sticky and s.music_on and s.music_screen:
        await s.show(**s.music_screen)
    elif not s.sticky:
        await s.show("face", mood="happy")
