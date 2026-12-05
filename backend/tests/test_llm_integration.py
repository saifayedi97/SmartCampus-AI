"""The agent with an LLM server (simulated): valid answers are used, broken ones never break the conversation."""

import json

import httpx
import pytest

from app.ai import llm
from app.ai.nlu import analyze, merge_nlu
from app.core.config import settings
from tests.conftest import Chat


class FakeResponse:
    def __init__(self, content: str):
        self._content = content

    def raise_for_status(self):
        return None

    def json(self):
        return {"choices": [{"message": {"content": self._content}}]}


@pytest.fixture()
def fake_llm(monkeypatch):
    """Route chat completions to a function(messages) -> str; NLU and rewrite prompts are told apart by the system prompt."""
    calls = []

    def install(answer):
        def post(url, json=None, **_):  # noqa: A002 - mirrors httpx.post
            calls.append(json)
            out = answer(json["messages"])
            if isinstance(out, Exception):
                raise out
            return FakeResponse(out)

        monkeypatch.setattr(settings, "llm_base_url", "http://llm.test/v1")
        monkeypatch.setattr(llm.httpx, "post", post)
        return calls

    return install


def test_merge_keeps_confident_rule_language_and_adds_missing_slots():
    rules = analyze("Aslema, ena fel bac math w n7eb el robotique")
    out = {"language": "fr", "intent": "profile_info", "slots": {"interests": ["electronique"], "pedagogy": "pratique", "level": "LICENCE"}}
    language, intent, slots = merge_nlu(rules, out)
    assert language == "tn_arabizi"                     # confident rules win on language
    assert slots["level"] == "BAC"                       # a rule slot is never overwritten
    assert slots["pedagogy"] == "pratique"               # a missing slot is added
    assert "electronique" in slots["interests"]          # list slots are extended


def test_merge_without_llm_is_rules_only():
    rules = analyze("chnowa el formations elli 3andkom ?")
    assert merge_nlu(rules, None) == (rules.language, rules.intent, rules.slots)


def test_agent_uses_llm_nlu_and_rewrite(client, fake_llm):
    def answer(messages):
        if messages[0]["content"] == llm.NLU_SYSTEM:
            return json.dumps({"language": "tn_arabizi", "intent": "profile_info",
                               "slots": {"level": "BAC", "bac_section": "MATH", "interests": ["robotique"], "pedagogy": "pratique"}})
        draft = messages[1]["content"].split("Brouillon de réponse à reformuler:\n", 1)[1]
        return "Behi, fhemtek ! " + draft

    calls = fake_llm(answer)
    r = Chat(client).say("aslema, 3andi bac math w nheb nsana3 robotet")
    assert "robotique" in r["profile"]["interests"]
    assert r["profile"]["pedagogy"] == "pratique"
    assert r["reply"].startswith("Behi, fhemtek")
    assert not any("response_format" in c for c in calls)          # JSON mode off by default (slow on Ollama)
    assert all(c["model"] == settings.llm_model for c in calls)


def test_json_mode_is_optional(client, fake_llm, monkeypatch):
    monkeypatch.setattr(settings, "llm_json_mode", True)
    calls = fake_llm(lambda m: "{}")
    Chat(client).say("aslema")
    assert any(c.get("response_format") == {"type": "json_object"} for c in calls)


def test_json_is_extracted_from_chatty_output(fake_llm, monkeypatch):
    fake_llm(lambda m: 'Voici le JSON demandé :\n```json\n{"language": "fr", "intent": "ask_fees", "slots": {}}\n```')
    assert llm.llm_nlu("combien coûte la licence ?")["intent"] == "ask_fees"


def test_rewrite_can_be_disabled(client, fake_llm, monkeypatch):
    monkeypatch.setattr(settings, "llm_rewrite", False)
    calls = fake_llm(lambda m: json.dumps({"language": "fr", "intent": "greeting", "slots": {}}) if m[0]["content"] == llm.NLU_SYSTEM else "REWRITTEN")
    r = Chat(client).say("Bonjour, je suis en terminale et j'aime les maths")
    assert "REWRITTEN" not in r["reply"]
    assert all(c["messages"][0]["content"] == llm.NLU_SYSTEM for c in calls)


def test_rewrite_that_changes_a_figure_is_rejected(client, fake_llm):
    def answer(messages):
        if messages[0]["content"] == llm.NLU_SYSTEM:
            return "{}"
        draft = messages[1]["content"].split("Brouillon de réponse à reformuler:\n", 1)[1]
        return draft.replace("6 003", "5 000").replace("6003", "5000")  # hallucinated fee

    fake_llm(answer)
    r = Chat(client).say("9adeh el frais mta3 el licence big data ?")
    assert "6 003" in r["reply"] or "6003" in r["reply"]
    assert "5 000" not in r["reply"]


def test_preserves_facts_and_grounded():
    assert llm.preserves_facts("Frais : 6 003 DT / an, 3 ans", "El frais 6003 DT fel 3am, 3 snin")
    assert not llm.preserves_facts("Frais : 6 003 DT / an", "El frais 5000 DT")
    assert not llm.preserves_facts("Durée 3 ans", "Durée 3 ans, 800 DT")      # invented figure
    assert llm.preserves_facts("Dites-moi ce que vous aimez.", "9olli chnowa t7eb ta9ra, nsa3dek ba3d")  # Arabizi letters
    assert llm.grounded("Le stage dure 2 mois", "[Fiche] stage obligatoire de 2 mois en entreprise")
    assert not llm.grounded("Le stage dure 6 mois", "[Fiche] stage obligatoire de 2 mois")


@pytest.mark.parametrize("bad", ["pas du json du tout", "{\"language\": 42, \"slots\": \"x\"}", httpx.ConnectError("refused")])
def test_broken_or_unreachable_llm_falls_back_to_rules(client, fake_llm, bad):
    fake_llm(lambda m: bad)
    r = Chat(client).say("9adeh el frais mta3 el licence big data ?")
    assert r["language"] == "tn_arabizi"
    assert "DT" in r["reply"]


def test_audio_without_whisper_model_is_a_clear_503(client, monkeypatch):
    from app.ai import stt

    def broken():
        raise stt.STTUnavailable("Modèle Whisper « small » indisponible")

    monkeypatch.setattr(stt, "_local_model", broken)
    chat = Chat(client)
    res = client.post("/api/v1/chat/audio", data={"conversation_id": chat.cid}, files={"file": ("a.wav", b"RIFF0000", "audio/wav")},
                      headers=chat.headers)
    assert res.status_code == 503
    assert res.json()["code"] == "STT_UNAVAILABLE"
