from app.ai.orientation import recommend
from app.ai.qcm import generate_qcm, grade_qcm, public_questions
from app.ai.rag import search


def test_rag_retrieves_official_page_from_arabizi(db):
    results = search(db, "chnowa el modules mta3 licence big data", k=3)
    assert results
    assert any("Big Data" in r.title for r in results)


def test_rag_fee_question_hits_catalogue(db):
    results = search(db, "frais de scolarité du cycle préparatoire", k=4)
    assert any("Préparatoire" in r.title or "Prépa" in r.title for r in results)


def test_orientation_practical_profile_prefers_licence(db):
    profile = {"level": "BAC", "bac_section": "MATH", "interests": ["informatique", "math"], "pedagogy": "pratique",
               "progressive": True, "career_goal": "ingénieur logiciel", "considered": ["prepa", "licence"]}
    matches = recommend(db, profile)
    assert matches[0].cycle == "LICENCE"
    assert {m.cycle for m in matches} >= {"LICENCE", "PREPA"}  # hesitation: both cycles are shown
    assert all(m.reasons for m in matches)


def test_orientation_respects_access_level(db):
    matches = recommend(db, {"level": "LICENCE", "interests": ["informatique"]})
    assert matches and all(m.cycle in {"INGENIEUR", "MASTER", "ISB_MASTER"} for m in matches)


def test_qcm_generation_and_grading():
    questions = generate_qcm("LICENCE", ["data", "ia", "informatique"], {"level": "BAC", "average": 15}, seed=1)
    knowledge = [q for q in questions if q["type"] == "knowledge"]
    assert len(knowledge) == 8
    assert {"data", "ia"} & {q["domain"] for q in knowledge}
    assert all("answer_index" not in q for q in public_questions(questions))
    perfect = {q["id"]: q["answer_index"] for q in knowledge}
    perfect["mot-1"] = 0
    report = grade_qcm(questions, perfect)
    assert report["score"] == 100.0
    assert report["level"] == "solide"
    assert report["motivations"]
