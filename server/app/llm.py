"""The model: qwen3.8 on the home PC through Ollama's Anthropic-compatible /v1/messages.

Same pattern as Receptio's local path: the Anthropic SDK with base_url, thinking off.
"""

from __future__ import annotations

import re

from anthropic import AsyncAnthropic, Timeout

from .config import LLM_KEY, LLM_MODEL, LLM_URL

client = AsyncAnthropic(base_url=LLM_URL, api_key=LLM_KEY, max_retries=1, timeout=Timeout(90.0, connect=5.0))
MODEL = LLM_MODEL

_THINK = re.compile(r"<think>.*?</think>\s*", re.S)


# The model sometimes writes a Cyrillic letter that looks Latin ("tilacoidе"); the voice would stumble on it.
_HOMOGLYPHS = str.maketrans("аеорсхуіАЕОРСХКМТВН", "aeopcxyiAEOPCXKMTBH")


# Spellings the model gets wrong often enough to be heard by students.
_FIXES = [(re.compile(r"\bglicoz", re.I), "glucoz"), (re.compile(r"\btilacocid", re.I), "tilacoid"), (re.compile(r"\blantul\b"), "lanțul"),
          # words the model keeps misspelling in chat (seen 28 Oct)
          (re.compile(r"\buici\b", re.I), "uiți"), (re.compile(r"\blasi\b"), "lași"), (re.compile(r"\bmatea\b"), "mate")]


def clean(text: str) -> str:
    """Drop empty <think> blocks, look-alike Cyrillic letters and markdown that would be read aloud."""
    text = _THINK.sub("", text).translate(_HOMOGLYPHS)
    for pattern, good in _FIXES:
        text = pattern.sub(lambda m, g=good: g if m.group(0)[0].islower() else g.capitalize(), text)
    text = re.sub(r"\*\*|__|#+ |`", "", text)
    return text.strip()


async def warm(system: str, tools: list) -> None:
    """Prefill the prompt once (max_tokens=1) so the next real turn starts fast."""
    try:
        await client.messages.create(model=MODEL, max_tokens=1, thinking={"type": "disabled"}, system=system, tools=tools,
                                     messages=[{"role": "user", "content": "salut"}])
    except Exception:  # noqa: BLE001 - only an optimisation
        pass
