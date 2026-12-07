from app.agent import _QUIZ_START, _meta
from app.safety import _plain


def test_plan_narration_is_not_said():
    assert _meta("The user is asking me to ask them a question about photosynthesis.")
    assert _meta("I should start a quiz using the quiz_start function with the lesson_id 1 (Biologie, Fotosinteza).")
    assert _meta("Let me call quiz_start with lesson_id 1.")
    assert _meta("Utilizatorul vrea o întrebare din fotosinteză.")


def test_normal_answers_are_said():
    assert not _meta("Fotosinteza e procesul prin care plantele verzi transformă lumina în energie chimică.")
    assert not _meta("În engleză, fotosinteza se spune <en>photosynthesis</en>.")
    assert not _meta("Pun <en>Let Me Love You</en> de la <en>Justin Bieber</en>.")
    assert not _meta("Hai să începem! Sunt 6 întrebări din Fotosinteza.")


def test_english_practice_is_not_muted():
    assert not _meta("Let me tell you about my weekend, it was great.", "How was your weekend? Can you tell me?")


def test_quiz_phrases_start_the_quiz():
    for said in ["Îmi poți pune, te rog, o întrebare din fotosinteză?", "Pune-mi o întrebare din fotosinteză",
                 "Întreabă-mă ceva din fotosinteză", "Ascultă-mă la bio", "Dă-mi niște întrebări din lecția de fotosinteză",
                 "pune-mi niste intrebari"]:
        assert _QUIZ_START.search(_plain(said)), said
    m = _QUIZ_START.search(_plain("Îmi poți pune, te rog, o întrebare din fotosinteză?"))
    assert next(g for g in m.groups() if g) == "fotosinteza"


def test_ordinary_questions_do_not_start_a_quiz():
    for said in ["Am o întrebare din fotosinteză: ce e clorofila?", "Dar o întrebare, cât e ceasul?", "Ce întrebări pot să-ți pun?"]:
        assert not _QUIZ_START.search(_plain(said)), said


def test_quiz_request_during_quiz_restarts_it():
    import inspect
    from app import agent
    src = inspect.getsource(agent.turn)
    assert src.index("_QUIZ_START.search") < src.index("_quiz_turn(s, user_text)")
