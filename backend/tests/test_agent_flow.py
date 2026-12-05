"""End-to-end agentic scenario from the project specification (Premier échange -> Relance)."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.models.users import HumanTask, Notification, PreRegistration
from app.services.followup import run_followup
from tests.conftest import Chat, login


def test_full_candidate_journey(client, db, admin_headers):
    chat = Chat(client)
    # 1. Premier échange (Arabizi): profile is memorised and an adapted question is asked.
    r = chat.say("Aslema, ena fel bac math w n7eb el maths w l'informatique ama mhayer bin prepa w licence")
    assert r["language"] == "tn_arabizi"
    assert r["action"] == "ask_profile"
    assert set(r["profile"]["interests"]) == {"math", "informatique"}

    # 2. Orientation: 2-3 justified recommendations.
    r = chat.say("nheb nwalli ingénieur logiciel ama n7eb 7aja pratique w progressive")
    assert r["action"] == "recommend"
    assert 2 <= len(r["cards"]) <= 3
    assert r["cards"][0]["cycle"] == "LICENCE"
    assert r["sources"]

    # Language is kept on short answers.
    r = chat.say("9adech el flous mta3 el prepa?")
    assert "DT" in r["reply"]

    # 3. Préinscription with explicit consent.
    chat.say("nheb nsajel")
    r = chat.say("1")
    assert r["language"] == "tn_arabizi"
    chat.say("Amira Trabelsi")
    chat.say("amira.trabelsi@example.com")
    chat.say("98 765 432")
    r = chat.say("ey")
    assert r["ui"]["type"] == "prereg_done"
    token = {"Authorization": f"Bearer {r['ui']['auth_token']}"}
    prereg_id = r["ui"]["pre_registration_id"]

    # 4. QCM ciblé: the appointment is refused until the QCM is done.
    r = chat.say("nheb maw3ed lel entretien")
    assert r["ui"]["type"] == "qcm"
    qcm = client.get(f"/api/v1/me/qcm/{r['ui']['qcm_id']}", headers=token).json()
    answers = {q["id"]: 0 for q in qcm["questions"]}
    result = client.post(f"/api/v1/me/qcm/{qcm['id']}/submit", json={"answers": answers}, headers=token).json()
    assert 0 <= result["score"] <= 100

    # 5. Rendez-vous.
    r = chat.say("nheb maw3ed lel entretien")
    assert "1." in r["reply"]
    r = chat.say("1")
    assert r["ui"]["type"] == "appointment"
    dossier = client.get("/api/v1/me/dossier", headers=token).json()
    assert dossier["pre_registrations"][0]["status"] == "INTERVIEW_SCHEDULED"
    kinds = {n["kind"] for n in client.get("/api/v1/me/notifications", headers=token).json()}
    assert {"CONFIRMATION", "INVITATION"} <= kinds

    # Staff views: summary + QCM synthesis available for the interviewer.
    interviewer = login(client, "entretien@smartcampus.tn", "Admin123!")
    detail = client.get(f"/api/v1/staff/candidates/{prereg_id}", headers=interviewer).json()
    assert detail["qcm"]["report"]["summary"]
    assert detail["conversation_summary"]["text"]
    assert detail["recommendations"]

    # RESPONSIBLE ISB cannot see an IIT file.
    isb = login(client, "responsable.isb@smartcampus.tn", "Admin123!")
    assert client.get(f"/api/v1/staff/candidates/{prereg_id}", headers=isb).status_code == 403

    # Human decision only.
    iit = login(client, "responsable.iit@smartcampus.tn", "Admin123!")
    assert client.patch(f"/api/v1/staff/pre-registrations/{prereg_id}", json={"status": "ACCEPTED"}, headers=iit).status_code == 200

    dash = client.get("/api/v1/staff/dashboard", headers=admin_headers).json()
    assert dash["agent"]["turns"] > 0 and "tn_arabizi" in dash["agent"]["languages"]


def test_unknown_question_is_escalated(chat, db):
    r = chat.say("Est-ce que vous avez une formation en médecine dentaire ?")
    assert r["ui"].get("ticket_id")
    assert db.get(HumanTask, r["ui"]["ticket_id"]).kind == "QUESTION_UNANSWERED"


def test_human_handoff(chat):
    r = chat.say("nheb nkalem conseiller humain")
    assert r["action"] == "escalate" and r["ui"]["ticket_id"]


def test_followup_reminds_then_escalates(client, db):
    chat = Chat(client)
    chat.say("nheb nsajel fel licence big data")
    chat.say("Youssef Kammoun")
    chat.say("youssef.k@example.com")
    chat.say("55 111 222")
    r = chat.say("oui")
    prereg_id = r["ui"]["pre_registration_id"]
    pr = db.get(PreRegistration, prereg_id)
    pr.last_activity_at = datetime.now(UTC) - timedelta(days=30)
    db.commit()

    now = datetime.now(UTC)
    for _ in range(3):
        run_followup(db, now=now)
    db.expire_all()
    reminders = db.scalars(select(Notification).where(Notification.pre_registration_id == prereg_id, Notification.kind == "REMINDER")).all()
    assert len(reminders) == 2
    assert db.scalar(select(HumanTask).where(HumanTask.pre_registration_id == prereg_id, HumanTask.kind == "INACTIVE_CANDIDATE"))


def test_conversation_requires_session_token(client):
    s = client.post("/api/v1/chat/sessions").json()
    res = client.post("/api/v1/chat/messages", json={"conversation_id": s["conversation_id"], "text": "salut"}, headers={"X-Session-Token": "wrong"})
    assert res.status_code == 403
