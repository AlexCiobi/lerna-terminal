"""SQLite storage: lessons, planner, student facts, moods, quiz results, settings."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from typing import Any, Iterator

from .config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS lessons (
  id INTEGER PRIMARY KEY,
  created_at TEXT NOT NULL,
  subject TEXT NOT NULL,
  title TEXT NOT NULL,
  data TEXT NOT NULL,          -- JSON: summary, terms, formulas, flashcards, questions, transcript
  photos TEXT NOT NULL         -- JSON list of file names
);
CREATE TABLE IF NOT EXISTS planner (
  id INTEGER PRIMARY KEY,
  created_at TEXT NOT NULL,
  title TEXT NOT NULL,
  subject TEXT NOT NULL DEFAULT '',
  kind TEXT NOT NULL DEFAULT 'tema',   -- test | tema | altceva
  due TEXT NOT NULL,                   -- YYYY-MM-DD
  done INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS facts (
  id INTEGER PRIMARY KEY,
  created_at TEXT NOT NULL,
  text TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS moods (
  id INTEGER PRIMARY KEY,
  created_at TEXT NOT NULL,
  score INTEGER NOT NULL,              -- 1..5
  note TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS quiz_results (
  id INTEGER PRIMARY KEY,
  created_at TEXT NOT NULL,
  lesson_id INTEGER NOT NULL,
  question TEXT NOT NULL,
  verdict TEXT NOT NULL                -- corect | partial | gresit
);
CREATE TABLE IF NOT EXISTS alarms (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  at TEXT NOT NULL,                    -- local time, YYYY-MM-DDTHH:MM
  label TEXT NOT NULL DEFAULT '',
  done INTEGER NOT NULL DEFAULT 0,
  kind TEXT NOT NULL DEFAULT 'alarm'   -- alarm (rings until a button) | reminder (said once, card on screen)
);
CREATE TABLE IF NOT EXISTS settings (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
"""


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


@contextmanager
def conn() -> Iterator[sqlite3.Connection]:
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    try:
        yield c
        c.commit()
    finally:
        c.close()


def init() -> None:
    with conn() as c:
        c.executescript(SCHEMA)
        cols = [r[1] for r in c.execute("PRAGMA table_info(alarms)")]
        if "kind" not in cols:  # databases made before reminders
            c.execute("ALTER TABLE alarms ADD COLUMN kind TEXT NOT NULL DEFAULT 'alarm'")


def rows(sql: str, args: tuple = ()) -> list[dict[str, Any]]:
    with conn() as c:
        return [dict(r) for r in c.execute(sql, args).fetchall()]


def execute(sql: str, args: tuple = ()) -> int:
    with conn() as c:
        cur = c.execute(sql, args)
        return cur.lastrowid or cur.rowcount


# Lessons

def lesson_add(subject: str, title: str, data: dict[str, Any], photos: list[str]) -> int:
    return execute(
        "INSERT INTO lessons (created_at, subject, title, data, photos) VALUES (?,?,?,?,?)",
        (now(), subject, title, json.dumps(data, ensure_ascii=False), json.dumps(photos)),
    )


def lesson_get(lesson_id: int) -> dict[str, Any] | None:
    r = rows("SELECT * FROM lessons WHERE id=?", (lesson_id,))
    if not r:
        return None
    out = r[0]
    out["data"] = json.loads(out["data"])
    out["photos"] = json.loads(out["photos"])
    return out


def lessons_list() -> list[dict[str, Any]]:
    out = rows("SELECT id, created_at, subject, title, data FROM lessons ORDER BY id DESC")
    for r in out:
        d = json.loads(r.pop("data"))
        r["summary"] = d.get("summary", [])[:2]
        r["questions"] = len(d.get("questions", []))
    return out


# Planner

def planner_add(title: str, subject: str, due: str, kind: str) -> int:
    return execute(
        "INSERT INTO planner (created_at, title, subject, kind, due) VALUES (?,?,?,?,?)",
        (now(), title, subject, kind, due),
    )


def planner_list(include_done: bool = False) -> list[dict[str, Any]]:
    sql = "SELECT * FROM planner" + ("" if include_done else " WHERE done=0") + " ORDER BY due, id"
    return rows(sql)


# Settings

def setting(key: str, default: str = "") -> str:
    r = rows("SELECT value FROM settings WHERE key=?", (key,))
    return r[0]["value"] if r else default


def set_setting(key: str, value: str) -> None:
    execute("INSERT INTO settings (key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))
