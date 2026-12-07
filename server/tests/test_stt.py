import array
import math

from app import stt

HINT = stt.HINT


def tone(amp: int, seconds: float = 1.0) -> bytes:
    n = int(16000 * seconds)
    return array.array("h", (int(amp * math.sin(i / 8)) for i in range(n))).tobytes()


def test_level():
    assert stt.level(b"\x00\x00" * 32000) == 0
    assert stt.level(tone(3000)) > stt.QUIET
    assert stt.level(tone(100)) < stt.QUIET


def test_whisper_inventions_dropped():
    for t in ["Să vă mulțumim pentru vizionare.", "Vă mulțumesc pentru vizionare!", "Abonați-vă la canal!",
              "Subtitrare realizată de comunitatea Amara.org", "Thanks for watching!", "Mulțumesc."]:
        assert stt.hallucinated(t), t


def test_prompt_echo_dropped():
    assert stt.hallucinated("Am test, temă, pune-mi muzică.", quiet=True)
    assert stt.hallucinated("Lerna, asculta-mă la leccie, am test, teme, pune-mi muzică.", quiet=True)
    assert not stt.hallucinated("Lerna, ascultă-mă la lecție, am test.")  # said out loud: a real request


def test_real_answers_kept():
    for t in ["Întulpină.", "Aerul.", "Bagă-mi niște muzică reggae.", "Da, ce-i aia glucoză?",
              "Mulțumesc, Lerna!", "Am test la mate joi.", "Pune-mi muzică.", "Bagă-mi niște muzică reggae.",
              "Lerna, ascultă-mă la bio.", "Am test mâine."]:
        assert not stt.hallucinated(t), t


def test_music_spellings():
    assert stt.fix_music_words("Boss, bagă-mi niște rege, te rog.") == "Boss, bagă-mi niște reggae, te rog."
    assert stt.fix_music_words("Pune-mi ceva reghe") == "Pune-mi ceva reggae"
    assert stt.fix_music_words("Vreau muzică low fi") == "Vreau muzică lo-fi"
    for t in ["Cine a fost primul rege al României?", "Vreau să învăț despre primul rege.", "Ascultă-mă la istorie, la regele Carol."]:
        assert stt.fix_music_words(t) == t, t
    assert stt.fix_music_words("Boss, bagă și mii niște rege, te rog eu.") == "Boss, bagă și mii niște reggae, te rog eu."
