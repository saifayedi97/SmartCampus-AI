import pytest

from app.ai.nlu import analyze, detect_language


@pytest.mark.parametrize(
    ("text", "language"),
    [
        ("Bonjour, je voudrais connaître les frais de la licence", "fr"),
        ("Aslema, n7eb el maths w l'informatique ama mhayer bin prepa w licence", "tn_arabizi"),
        ("عسلامة، نحب نقرا الإعلامية، قداش السوم متاع البريبا؟", "tn_arabic"),
        ("ما هي شروط القبول في الماجستير؟", "ar"),
        ("What programs do you offer in AI?", "en"),
    ],
)
def test_language_detection(text, language):
    assert detect_language(text).language == language


def test_code_switching_detected():
    assert detect_language("chnowa les conditions mta3 el cycle ingenieur?").code_switching


@pytest.mark.parametrize(
    ("text", "intent"),
    [
        ("9adech el flous mta3 el prepa?", "ask_fees"),
        ("nheb nsajel fel licence", "preregister"),
        ("je veux parler à un conseiller humain", "human"),
        ("Quelle est la différence entre la prépa et la licence ?", "compare"),
        ("nheb maw3ed lel entretien", "appointment"),
        ("Trouver mon orientation", "orientation"),
        ("ey", "affirm"),
    ],
)
def test_intents(text, intent):
    assert analyze(text).intent == intent


def test_profile_slots_from_arabizi():
    slots = analyze("3andi bac sciences w n7eb el informatique, moyenne 14.5").slots
    assert slots["level"] == "BAC"
    assert slots["bac_section"] == "SCIENCES"
    assert "informatique" in slots["interests"]
    assert slots["average"] == 14.5


def test_negation_becomes_dislike():
    slots = analyze("je n'aime pas la physique, je préfère le business").slots
    assert slots["dislikes"] == ["physique"]
    assert slots["interests"] == ["business"]
