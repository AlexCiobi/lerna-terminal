from app.music import speakable
from app.tts import MUSIC_WORDS, segments, tag_english

NAMES = set(MUSIC_WORDS) | {"Bob Marley & The Wailers", "Three Little Birds", "Exodus", "Jimmy Cliff", "Irina Rimes"}


def test_names_are_read_in_english():
    out = tag_english("Pun ceva de la Bob Marley & The Wailers, e reggae clasic.", NAMES)
    assert out == "Pun ceva de la <en>Bob Marley & The Wailers</en>, e <en>reggae</en> clasic."


def test_already_tagged_text_is_not_tagged_twice():
    assert tag_english("Am pus <en>Exodus</en>.", NAMES) == "Am pus <en>Exodus</en>."


def test_romanian_text_and_romanian_names_stay_romanian():
    assert tag_english("Hai să facem o pauză de la temă.", NAMES) == "Hai să facem o pauză de la temă."
    assert segments(tag_english("Îți pun Irina Rimes.", NAMES)) == [("ro", "Îți pun"), ("en", "Irina Rimes.")]


def test_titles_are_said_without_versions():
    assert speakable("Three Little Birds/Three Little Birds (Dub)") == "Three Little Birds"
    assert speakable("Stronger (Remastered 2007)") == "Stronger"
    assert speakable("SICKO MODE (feat. Drake)") == "SICKO MODE"
    assert speakable("No Woman, No Cry - Live At The Lyceum") == "No Woman, No Cry"


def test_fillers_dropped():
    from app.tts import drop_fillers
    assert drop_fillers("Hm, ce vrei să spui cu asta?") == "Ce vrei să spui cu asta?"
    assert drop_fillers("Hmm... bună întrebare.") == "Bună întrebare."
    assert drop_fillers("Hm.") == ""
    for t in ["Ham, ce câine!", "Aha, înțeleg.", "Mă duc acasă."]:
        assert drop_fillers(t) == t
