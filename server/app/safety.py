"""Crisis check before the model: a fixed, human reply, never improvised."""

from __future__ import annotations

import re
import unicodedata

# Idioms ("mor de râs", "mă omor cu tema", "mă omor după pizza") must not trigger it.
_NOT_IDIOM = r"(?!\s+(de|cu|dupa|la|din)\b)"
_PATTERNS = [
    r"\bsa ma (omor|sinucid|arunc de|tai pe)\b" + _NOT_IDIOM,
    r"\bma (omor|sinucid)\b" + _NOT_IDIOM,
    r"\bsinucid",
    r"\bnu mai vreau sa (traiesc|exist)\b",
    r"\bvreau sa mor\b" + _NOT_IDIOM,
    r"\bnu mai are rost sa traiesc\b",
    r"\bimi fac rau\b",
    r"\bma (autoranesc|tai pe (maini|mana|brate))\b",
    r"\bma (bate|abuzeaza|loveste|ameninta) (tata|mama|cineva|un adult|profesorul|iubitul)\b",
    r"\b(tata|mama|cineva|un adult) ma (bate|abuzeaza|loveste)\b",
]
_RE = re.compile("|".join(_PATTERNS))

REPLY = (
    "Îmi pare tare rău că treci prin asta și mă bucur că mi-ai spus. "
    "Eu sunt doar un AI, iar tu meriți să vorbești acum cu un om. "
    "Spune-i unui adult în care ai încredere, un părinte, un profesor sau consilierul școlii. "
    "Poți suna gratuit oricând la Telefonul Copilului, 116 111. "
    "Dacă ești în pericol chiar acum, sună la 112."
)

CARD = {"view": "card", "kind": "help", "title": "Nu ești singur", "body": "Telefonul Copilului\n116 111 (gratuit)\nUrgență: 112", "footer": "Vorbește cu un adult de încredere"}


def _plain(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    return "".join(ch for ch in text if not unicodedata.combining(ch))


def is_crisis(text: str) -> bool:
    return bool(_RE.search(_plain(text)))
