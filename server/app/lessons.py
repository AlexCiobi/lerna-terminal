"""Photo of a notebook page -> a structured lesson, read by the same model (vision)."""

from __future__ import annotations

import base64
import io
import json
import logging
import re
import time
import uuid
from typing import Any

from PIL import Image, ImageOps

from . import db
from .config import UPLOADS
from .llm import MODEL, client

log = logging.getLogger("lessons")

PROMPT = """Ești asistentul unui elev de liceu din România. Primești poze cu notițele lui de la oră (caiet, tablă sau fișă).

Pasul 1: transcrie fidel tot textul din poze, cu diacritice. Nu inventa nimic ce nu se vede.
Pasul 2: din DOAR ce e în poze, construiește lecția.

Răspunde EXCLUSIV cu un obiect JSON valid, fără alt text, cu exact aceste chei:
{
  "subject": "materia (ex. Biologie, Matematică, Istorie, Română, Fizică, Chimie, Engleză)",
  "title": "titlul lecției, scurt",
  "transcript": "textul transcris din poze",
  "summary": ["3-6 idei principale, fiecare o propoziție scurtă"],
  "terms": [{"term": "termen", "def": "definiția din notițe, scurt"}],
  "formulas": ["formule sau reguli, dacă există, altfel listă goală"],
  "flashcards": [{"q": "întrebare scurtă", "a": "răspuns scurt"}],
  "questions": [{"q": "întrebare de verificare orală", "answer": "răspunsul corect, din notițe", "hint": "un indiciu"}]
}
Pune 5-8 întrebări, de la ușor la greu, la care se poate răspunde oral în 1-2 propoziții. Totul în română corectă."""


def _prepare(raw: bytes) -> tuple[str, str]:
    """Save the upload and return (file name, base64 JPEG resized to 1600 px max)."""
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGB")
    name = f"{uuid.uuid4().hex[:12]}.jpg"
    img.save(UPLOADS / name, "JPEG", quality=88)
    img.thumbnail((1600, 1600))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=85)
    return name, base64.b64encode(buf.getvalue()).decode()


def _parse(text: str) -> dict[str, Any]:
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("no JSON object in reply")
    data = json.loads(text[start : end + 1])
    for key in ("summary", "terms", "formulas", "flashcards", "questions"):
        if not isinstance(data.get(key), list):
            data[key] = []
    data["questions"] = [q for q in data["questions"] if isinstance(q, dict) and q.get("q") and q.get("answer")]
    if not data.get("title") or not data.get("subject"):
        raise ValueError("missing title or subject")
    return data


async def from_photos(photos: list[bytes]) -> dict[str, Any]:
    """Read the photos, store the lesson, return it as stored."""
    names, content = [], []
    for raw in photos[:4]:
        name, b64 = _prepare(raw)
        names.append(name)
        content.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": b64}})
    content.append({"type": "text", "text": PROMPT})

    last_error: Exception | None = None
    for attempt in range(2):
        t0 = time.monotonic()
        r = await client.messages.create(
            model=MODEL, max_tokens=3000, thinking={"type": "disabled"},
            messages=[{"role": "user", "content": content}],
        )
        text = "".join(b.text for b in r.content if b.type == "text")
        log.info("lesson read in %.1fs (attempt %d)", time.monotonic() - t0, attempt + 1)
        try:
            data = _parse(text)
            break
        except (ValueError, json.JSONDecodeError) as e:
            last_error = e
            log.warning("lesson JSON unusable: %s", e)
    else:
        raise RuntimeError(f"nu am putut citi lecția: {last_error}")

    subject, title = data.pop("subject").strip(), data.pop("title").strip()
    lesson_id = db.lesson_add(subject, title, data, names)
    return db.lesson_get(lesson_id) or {}
