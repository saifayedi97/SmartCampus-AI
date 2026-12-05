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


def chat_json(messages: list[dict], max_tokens: int = 500) -> dict | None:
    raw = chat(messages, temperature=0.0, max_tokens=max_tokens, json_mode=True)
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


def llm_nlu(text: str) -> dict | None:
    return chat_json([{"role": "system", "content": NLU_SYSTEM}, {"role": "user", "content": text}])


def rewrite_in_language(draft: str, language: str, user_message: str, context: str = "") -> str | None:
    """Rewrite a factual draft answer naturally in the user's language, without adding facts."""
    system = (
        "Tu es SmartCampus AI, conseiller d'orientation de l'IIT (Sfax) et de l'ISB. "
        f"Réponds en {LANGUAGE_NAMES.get(language, 'français')}, de façon chaleureuse, claire et concise. "
        "Règles: n'ajoute AUCUN fait (prix, durée, condition) absent du brouillon ou du contexte officiel; "
        "garde les chiffres, noms de formations et listes du brouillon; ne prends jamais de décision d'admission; "
        "si une info manque, dis-le et propose un conseiller humain."
    )
    user = f"Message du candidat: {user_message}\n\nContexte officiel:\n{context[:3000]}\n\nBrouillon de réponse à reformuler:\n{draft}"
    return chat([{"role": "system", "content": system}, {"role": "user", "content": user}], max_tokens=700)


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
