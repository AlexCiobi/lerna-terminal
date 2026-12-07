from datetime import date, timedelta

import app.agent as agent
from app.agent import _ALARM_OFF
from app.safety import _plain

M = (date.today() + timedelta(days=1)).isoformat()
P = (date.today() + timedelta(days=2)).isoformat()


def fake(monkeypatch, alarms):
    done = []
    monkeypatch.setattr(agent.db, "rows", lambda q, a=(): [dict(id=i, at=at) for i, at in alarms])
    monkeypatch.setattr(agent.db, "execute", lambda q, a=(): done.append(a[0]))
    return done


def test_phrases():
    for said in ["Lena, poți să scoți, te rog, alarma de mâine la ora 7.", "Anulează alarma", "șterge alarma de la 7",
                 "nu mai vreau alarma de mâine", "oprește alarma de dimineață", "alarma de mâine scoate-o"]:
        assert _ALARM_OFF.search(_plain(said)), said
    for said in ["pune-mi o alarmă mâine la 7", "ce alarme am?", "trezește-mă la 8"]:
        assert not _ALARM_OFF.search(_plain(said)), said


def test_removes_both_seven_oclock_tomorrow(monkeypatch):
    done = fake(monkeypatch, [(14, f"{M}T07:00"), (15, f"{M}T07:00"), (16, f"{P}T09:00")])
    line = agent._alarm_off("Lena, poți să scoți, te rog, alarma de mâine la ora 7.")
    assert done == [14, 15] and line.startswith("Gata, am scos alarma de mâine")


def test_wrong_time_removes_nothing(monkeypatch):
    done = fake(monkeypatch, [(16, f"{P}T09:00")])
    assert agent._alarm_off("scoate alarma de la 7").startswith("N-am găsit") and done == []


def test_plain_cancel_takes_next(monkeypatch):
    done = fake(monkeypatch, [(1, f"{M}T07:00"), (2, f"{P}T09:00")])
    agent._alarm_off("anulează alarma")
    assert done == [1]


def test_all(monkeypatch):
    done = fake(monkeypatch, [(1, f"{M}T07:00"), (2, f"{P}T09:00")])
    assert agent._alarm_off("șterge toate alarmele") == "Gata, am scos toate alarmele." and done == [1, 2]


def test_none(monkeypatch):
    fake(monkeypatch, [])
    assert agent._alarm_off("scoate alarma") == "N-ai nicio alarmă pusă."
