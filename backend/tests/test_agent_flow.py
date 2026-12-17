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

    assert "physique" in r["reply"].lower()                           # grades are asked before any recommendation

    # 2. The candidate answers something else: the agent records it and asks for the grades once more.
    r = chat.say("nheb nwalli ingénieur logiciel ama n7eb 7aja pratique w progressive")
    assert r["action"] == "ask_profile"
    assert "math" in r["reply"].lower() and "physique" in r["reply"].lower()
    r = chat.say("15 w 12 w 16")  # short answer, understood in the context of the question
    assert r["profile"]["grades"] == {"math": 15.0, "physique": 12.0, "info": 16.0}
    assert r["action"] == "ask_profile"

    # 3. Orientation: 2-3 justified recommendations.
    r = chat.say("13.5")
    assert r["profile"]["average"] == 13.5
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


def test_no_recommendation_before_grades_and_follow_up_questions(client):
    chat = Chat(client)
    r = chat.say("ena fel bac w nheb n9ra ingenieur informatique")
    assert r["action"] == "ask_profile" and not r["cards"]           # used to recommend right away
    r = chat.say("bac sciences")
    assert r["action"] == "ask_profile" and "svt" in r["reply"].lower()
    r = chat.say("math 9, physique 11, svt 14")
    assert "math" not in r["profile"]["interests"]                   # a grade is not an interest
    r = chat.say("ma na3rech mazelt")                                # the average can be skipped
    r = chat.say("nheb nwalli développeur")
    assert r["action"] == "recommend"
    titles = [c["title"] for c in r["cards"]]
    assert "Génie Logiciel" in titles[0]
    assert not any("Préparatoire" in t for t in titles)              # 9/20 in maths: no prépa

    chat = Chat(client)
    r = chat.say("9adeh el frais mta3 el licence big data ?")
    r = chat.say("w el prepa ?")                                     # follow-up keeps the topic (fees)
    assert r["intent"] == "ask_fees" and "Préparatoire" in r["reply"] and "DT" in r["reply"]


def test_prereg_in_chat_creates_account_with_login_link(client):
    chat = Chat(client)
    for msg in ("nheb nsajel fi licence genie logiciel", "Sami Ben Salah", "sami.link@example.com", "22 333 444"):
        r = chat.say(msg)
    assert r["profile"].get("level") != "LICENCE"                  # "nsajel fi licence" is not the candidate's level
    r = chat.say("ey")
    assert r["ui"]["type"] == "prereg_done" and r["ui"]["account_created"]
    assert "sami.link@example.com" in r["reply"]
    link = r["ui"]["login_url"]
    assert "#/espace?cle=" in link

    # The link signs in on any device, and lets the candidate choose a password without the temporary one.
    token = link.split("cle=", 1)[1]
    s = client.post("/api/v1/auth/link", json={"token": token})
    assert s.status_code == 200, s.text
    headers = {"Authorization": f"Bearer {s.json()['access_token']}"}
    assert client.get("/api/v1/me/dossier", headers=headers).status_code == 200
    assert client.post("/api/v1/auth/password", json={"new_password": "MonMotDePasse1"}, headers=headers).status_code == 204
    assert client.post("/api/v1/auth/login", json={"email": "sami.link@example.com", "password": "MonMotDePasse1"}).status_code == 200

    # A login link is not a session token, and a normal session must give the current password.
    assert client.get("/api/v1/me/dossier", headers={"Authorization": f"Bearer {token}"}).status_code == 401
    normal = client.post("/api/v1/auth/login", json={"email": "sami.link@example.com", "password": "MonMotDePasse1"}).json()
    h2 = {"Authorization": f"Bearer {normal['access_token']}"}
    assert client.post("/api/v1/auth/password", json={"new_password": "Autre12345"}, headers=h2).status_code == 400
    assert client.post("/api/v1/auth/link", json={"token": "abc"}).status_code == 401
