"""Thin client for any OpenAI-compatible chat endpoint (Ollama, vLLM, LM Studio, TGI...).

The project targets an open-source model adapted with LoRA/QLoRA (see backend/finetune).
Serve it e.g. with Ollama (`ollama create smartcampus-tn -f Modelfile`) and set:
    LLM_BASE_URL=http://localhost:11434/v1
    LLM_MODEL=smartcampus-tn
If LLM_BASE_URL is empty or the call fails, callers fall back to deterministic logic.
"""

import json
import logging
import re

import httpx

from app.core.config import settings

log = logging.getLogger(__name__)

LANGUAGE_NAMES = {
    "fr": "français",
    "tn_arabizi": "dialecte tunisien écrit en Arabizi (lettres latines et chiffres 3, 7, 9, 5)",
    "tn_arabic": "dialecte tunisien (derja) en écriture arabe",
    "ar": "arabe standard",
    "en": "anglais",
}


def llm_enabled() -> bool:
    return bool(settings.llm_base_url)


def health() -> dict:
    """Is the LLM server reachable and does it serve the configured model? (shown in Administration)"""
    if not llm_enabled():
        return {"reachable": False, "model_available": False, "detail": "LLM_BASE_URL vide : mode règles"}
    try:
        res = httpx.get(f"{settings.llm_base_url.rstrip('/')}/models",
                        headers={"Authorization": f"Bearer {settings.llm_api_key}"}, timeout=3)
        res.raise_for_status()
        ids = [m.get("id", "") for m in res.json().get("data", [])]
        ok = any(i == settings.llm_model or i.split(":")[0] == settings.llm_model for i in ids)
        return {"reachable": True, "model_available": ok, "models": ids,
                "detail": "OK" if ok else f"Modèle {settings.llm_model} absent du serveur : mode règles"}
    except Exception as exc:  # noqa: BLE001
        return {"reachable": False, "model_available": False, "detail": f"Serveur LLM injoignable : {exc}"}


def chat(messages: list[dict], temperature: float | None = None, max_tokens: int = 600, json_mode: bool = False) -> str | None:
    if not llm_enabled():
        return None
    payload: dict = {
        "model": settings.llm_model,
        "messages": messages,
        "temperature": settings.llm_temperature if temperature is None else temperature,
        "max_tokens": max_tokens,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    try:
        res = httpx.post(
            f"{settings.llm_base_url.rstrip('/')}/chat/completions",
            json=payload,
            headers={"Authorization": f"Bearer {settings.llm_api_key}"},
            timeout=settings.llm_timeout_seconds,
        )
        res.raise_for_status()
        return res.json()["choices"][0]["message"]["content"].strip()
    except Exception as exc:  # noqa: BLE001
        log.warning("LLM call failed, using fallback: %s", exc)
        return None


def chat_json(messages: list[dict], max_tokens: int = 300) -> dict | None:
    # The JSON object is extracted from the text and every value is validated afterwards (nlu.merge_nlu), so the
    # server-side JSON mode is optional: with Ollama it constrains sampling with a grammar on the CPU, which is
    # very slow with Qwen's 151k-token vocabulary. A model fine-tuned to answer in JSON does not need it.
    raw = chat(messages, temperature=0.0, max_tokens=max_tokens, json_mode=settings.llm_json_mode)
    if not raw:
        return None
    match = re.search(r"\{.*\}", raw, flags=re.S)
    if not match:
        return None
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return None


NLU_SYSTEM = """Tu analyses les messages de futurs étudiants tunisiens (français, derja en arabe, Arabizi, code-switching).
Réponds UNIQUEMENT avec un JSON:
{"language": "fr|tn_arabizi|tn_arabic|ar|en",
 "intent": "greeting|thanks|ask_programs|ask_program_info|ask_fees|ask_admission|ask_careers|orientation|profile_info|compare|preregister|qcm|appointment|human|affirm|deny|other",
 "slots": {"level": "BAC|BAC_OBTAINED|PREPA|LICENCE|MASTER|null", "bac_section": "MATH|SCIENCES|INFO|TECHNIQUE|ECO|LETTRES|null",
           "average": number|null, "interests": [..], "dislikes": [..], "pedagogy": "pratique|theorique|null",
           "career_goal": string|null, "considered": ["prepa","licence","ingenieur","master","isb"]}}
Intérêts autorisés: math, physique, informatique, ia, data, reseaux, electronique, robotique, energie, mecanique, civil, industriel, chimie, architecture, business.
N'invente rien: mets null ou [] si l'information est absente."""


# The two builders below are shared with finetune/build_dataset.py: the fine-tuned model is trained
# on exactly the prompts it receives in production.
def nlu_messages(text: str) -> list[dict]:
    return [{"role": "system", "content": NLU_SYSTEM}, {"role": "user", "content": text}]


def rewrite_messages(draft: str, language: str, user_message: str, context: str = "") -> list[dict]:
    system = (
        "Tu es SmartCampus AI, conseiller d'orientation de l'IIT (Sfax) et de l'ISB. "
        f"Réponds en {LANGUAGE_NAMES.get(language, 'français')}, de façon chaleureuse, claire et concise. "
        "Règles: n'ajoute AUCUN fait (prix, durée, condition) absent du brouillon ou du contexte officiel; "
        "garde les chiffres, noms de formations et listes du brouillon; ne prends jamais de décision d'admission; "
        "si une info manque, dis-le et propose un conseiller humain."
    )
    user = f"Message du candidat: {user_message}\n\nContexte officiel:\n{context[:3000]}\n\nBrouillon de réponse à reformuler:\n{draft}"
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def llm_nlu(text: str) -> dict | None:
    return chat_json(nlu_messages(text))


# A figure is a digit run not glued to letters: in Arabizi, digits are letters (t7eb, 9olli, 3am, ba3d).
_NUMBER = re.compile(r"(?<![^\W\d_])\d+(?:[.,]\d+)?(?![^\W\d_])")


def _numbers(text: str) -> set[str]:
    # "6 003 DT" and "6003 DT" are the same fact; thousands separators are removed before comparing.
    text = re.sub(r"(?<=\d)[\s\u202f\u00a0](?=\d{3}\b)", "", text)
    return {n.replace(",", ".") for n in _NUMBER.findall(text)}


def preserves_facts(draft: str, rewritten: str) -> bool:
    """A rewrite must keep every figure of the draft (fees, durations, dates, ids) and add none."""
    return _numbers(draft) == _numbers(rewritten) and len(rewritten) >= 0.3 * len(draft)


def grounded(answer: str, context: str) -> bool:
    """Every figure of a free answer must come from the official passages it was generated from."""
    return bool(answer.strip()) and _numbers(answer) <= _numbers(context)


def rewrite_in_language(draft: str, language: str, user_message: str, context: str = "") -> str | None:
    """Rewrite a factual draft answer naturally in the user's language, without adding facts.
    Returns None (the draft is kept) when the model changed, dropped or invented a figure."""
    out = chat(rewrite_messages(draft, language, user_message, context), max_tokens=700)
    if out and not preserves_facts(draft, out):
        log.info("LLM rewrite rejected (figures changed)")
        return None
    return out


def answer_from_context(question: str, language: str, context: str) -> str | None:
    system = (
        "Tu es SmartCampus AI (IIT Sfax / ISB). Réponds UNIQUEMENT à partir du contexte officiel fourni, "
        f"en {LANGUAGE_NAMES.get(language, 'français')}. Cite la formation ou la page utilisée entre crochets [Titre]. "
        "Si le contexte ne contient pas la réponse, dis-le clairement et propose de transmettre la question à un conseiller."
    )
    return chat(
        [{"role": "system", "content": system}, {"role": "user", "content": f"Contexte:\n{context[:4000]}\n\nQuestion: {question}"}],
        max_tokens=600,
    )
