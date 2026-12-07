import pytest

from app.lessons import _parse


def test_parse_strips_think_and_fences():
    raw = '<think></think>```json\n{"subject": "Biologie", "title": "Celula", "summary": ["a"], "questions": [{"q": "Ce e?", "answer": "x"}, {"q": "fără răspuns"}]}\n```'
    d = _parse(raw)
    assert d["title"] == "Celula"
    assert d["questions"] == [{"q": "Ce e?", "answer": "x"}]
    assert d["terms"] == [] and d["flashcards"] == []


def test_parse_rejects_missing_title():
    with pytest.raises(ValueError):
        _parse('{"subject": "Biologie"}')
