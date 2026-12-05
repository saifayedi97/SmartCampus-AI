"""Build the supervised fine-tuning dataset (chat format) for the Tunisian / Arabizi adaptation.

Two tasks, both used by the running agent (app/ai/llm.py):
  1. NLU  : message (FR / Derja / Arabizi / code-switching) -> JSON {language, intent, slots}
            (same system prompt as llm.NLU_SYSTEM)
  2. STYLE: French factual answer -> same answer in Tunisian Derja (Arabic script) or Arabizi.

Examples are generated compositionally from hand-written fragments with *known* labels, so the
labels do not inherit the errors of the rule-based NLU. The evaluation sets in eval/ are disjoint.

    python -m finetune.build_dataset --n 3000 --out finetune/data/train.jsonl
"""

import argparse
import json
import random
from pathlib import Path

from app.ai.llm import nlu_messages, rewrite_messages
from app.ai.responses import T

GREET = {"fr": ["Bonjour", "Salut", "Bonsoir", ""], "tn_arabizi": ["Aslema", "3aslema", "Salam", "Ahla", ""], "tn_arabic": ["عسلامة", "السلام", "أهلا", ""]}
LEVEL = {
    "BAC": {"fr": ["je suis en terminale", "je passe le bac cette année", "je suis lycéen"], "tn_arabizi": ["ena fel bac", "nakra fi bac", "3andi bac 3am hedha"], "tn_arabic": ["أنا في الباك", "نقرا باك العام هذا"]},
    "BAC_OBTAINED": {"fr": ["j'ai eu mon bac", "j'ai obtenu le bac"], "tn_arabizi": ["5dhit el bac", "nja7t fel bac"], "tn_arabic": ["خذيت الباك", "نجحت في الباك"]},
    "LICENCE": {"fr": ["j'ai une licence", "je suis en L3"], "tn_arabizi": ["3andi licence", "kammelt licence"], "tn_arabic": ["عندي ليسانس", "كملت الليسانس"]},
    "PREPA": {"fr": ["je suis en prépa", "j'ai fini la prépa"], "tn_arabizi": ["ena fi prepa", "kammelt el prepa"], "tn_arabic": ["أنا في البريبا", "كملت البريبا"]},
}
SECTION = {
    "MATH": {"fr": "bac maths", "tn_arabizi": "bac math", "tn_arabic": "باك رياضيات"},
    "SCIENCES": {"fr": "bac sciences expérimentales", "tn_arabizi": "bac sciences", "tn_arabic": "باك علوم"},
    "INFO": {"fr": "bac informatique", "tn_arabizi": "bac info", "tn_arabic": "باك إعلامية"},
    "TECHNIQUE": {"fr": "bac technique", "tn_arabizi": "bac technique", "tn_arabic": "باك تقنية"},
    "ECO": {"fr": "bac économie et gestion", "tn_arabizi": "bac eco", "tn_arabic": "باك اقتصاد وتصرف"},
}
INTEREST = {
    "math": {"fr": "les maths", "tn_arabizi": "el maths", "tn_arabic": "الرياضيات"},
    "informatique": {"fr": "la programmation", "tn_arabizi": "el programmation", "tn_arabic": "البرمجة"},
    "ia": {"fr": "l'intelligence artificielle", "tn_arabizi": "el IA", "tn_arabic": "الذكاء الاصطناعي"},
    "data": {"fr": "l'analyse de données", "tn_arabizi": "el data", "tn_arabic": "البيانات"},
    "reseaux": {"fr": "la cybersécurité", "tn_arabizi": "el cyber", "tn_arabic": "الأمن السيبراني"},
    "electronique": {"fr": "l'électronique", "tn_arabizi": "el électronique", "tn_arabic": "الإلكترونيك"},
    "robotique": {"fr": "la robotique", "tn_arabizi": "el robotique", "tn_arabic": "الروبوتيك"},
    "energie": {"fr": "les énergies renouvelables", "tn_arabizi": "el énergie solaire", "tn_arabic": "الطاقة الشمسية"},
    "mecanique": {"fr": "la mécanique", "tn_arabizi": "el mécanique", "tn_arabic": "الميكانيك"},
    "civil": {"fr": "le bâtiment", "tn_arabizi": "el bni", "tn_arabic": "البناء"},
    "business": {"fr": "le business", "tn_arabizi": "el business", "tn_arabic": "التجارة"},
    "architecture": {"fr": "l'architecture", "tn_arabizi": "el architecture", "tn_arabic": "الهندسة المعمارية"},
    "physique": {"fr": "la physique", "tn_arabizi": "el physique", "tn_arabic": "الفيزياء"},
    "chimie": {"fr": "la chimie", "tn_arabizi": "el chimie", "tn_arabic": "الكيمياء"},
}
LIKE = {"fr": ["j'aime {x}", "je suis passionné par {x}", "{x} m'intéresse beaucoup"], "tn_arabizi": ["n7eb {x}", "nheb {x} barcha", "y3ajebni {x}"], "tn_arabic": ["نحب {x}", "يعجبني {x} برشا"]}
PEDAGOGY = {"pratique": {"fr": "je préfère une formation pratique", "tn_arabizi": "n7eb 7aja pratique mouch theorique", "tn_arabic": "نحب حاجة تطبيقية"},
            "theorique": {"fr": "je n'ai pas peur d'une formation théorique et intensive", "tn_arabizi": "ma ykhawfnich el théorique", "tn_arabic": "ما يخوفنيش النظري"}}
CYCLE = {"prepa": {"fr": "la prépa", "tn_arabizi": "el prepa", "tn_arabic": "البريبا"}, "licence": {"fr": "la licence", "tn_arabizi": "el licence", "tn_arabic": "الليسانس"},
         "ingenieur": {"fr": "le cycle ingénieur", "tn_arabizi": "el cycle ingénieur", "tn_arabic": "الهندسة"}, "master": {"fr": "le mastère", "tn_arabizi": "el mastère", "tn_arabic": "الماستر"}}
QUESTIONS = {
    "ask_fees": {"fr": ["combien coûte {c} ?", "quels sont les frais de {c} ?"], "tn_arabizi": ["9adech el flous mta3 {c} ?", "9adech yetkallef {c} ?"], "tn_arabic": ["قداش معاليم {c}؟", "قداش يتكلف {c}؟"]},
    "ask_admission": {"fr": ["quelles sont les conditions d'accès à {c} ?"], "tn_arabizi": ["chnowa chrout {c} ?"], "tn_arabic": ["شنية شروط {c}؟"]},
    "ask_careers": {"fr": ["quels débouchés après {c} ?"], "tn_arabizi": ["chnowa el 5edma ba3d {c} ?"], "tn_arabic": ["شنية الخدمة بعد {c}؟"]},
    "preregister": {"fr": ["je veux m'inscrire en {c}", "comment candidater à {c} ?"], "tn_arabizi": ["nheb nsajel fi {c}", "kifech nsajel fi {c} ?"], "tn_arabic": ["نحب نسجل في {c}", "كيفاش نسجل في {c}؟"]},
}
SIMPLE = {
    "human": {"fr": ["je veux parler à un conseiller humain", "passez-moi un responsable"], "tn_arabizi": ["nheb nkalem conseiller", "n7eb nkalem 3abd mel administration"], "tn_arabic": ["نحب نحكي مع مسؤول", "نحب نكلم بشر"]},
    "appointment": {"fr": ["je voudrais un rendez-vous pour l'entretien"], "tn_arabizi": ["nheb maw3ed lel entretien"], "tn_arabic": ["نحب موعد للمقابلة"]},
    "qcm": {"fr": ["où est mon QCM ?"], "tn_arabizi": ["win el QCM mte3i ?"], "tn_arabic": ["وين الـQCM متاعي؟"]},
    "thanks": {"fr": ["merci beaucoup"], "tn_arabizi": ["ya3tik saha", "barcha merci"], "tn_arabic": ["يعطيك الصحة"]},
    "affirm": {"fr": ["oui d'accord"], "tn_arabizi": ["ey behi", "mriguel"], "tn_arabic": ["إي باهي"]},
    "deny": {"fr": ["non merci"], "tn_arabizi": ["le, mouch tawa"], "tn_arabic": ["لا، موش توا"]},
    "ask_programs": {"fr": ["quelles formations proposez-vous ?"], "tn_arabizi": ["chnowa el formations elli 3andkom ?"], "tn_arabic": ["شنية التكوينات اللي عندكم؟"]},
    "orientation": {"fr": ["je ne sais pas quoi choisir, aidez-moi"], "tn_arabizi": ["mhayer, ma na3rech chnowa nekhtar"], "tn_arabic": ["متردد، ما نعرفش شنوة نختار"]},
}


def empty_slots() -> dict:
    return {"level": None, "bac_section": None, "average": None, "interests": [], "dislikes": [], "pedagogy": None, "career_goal": None, "considered": []}


def nlu_example(rng: random.Random) -> dict:
    lang = rng.choice(["fr", "tn_arabizi", "tn_arabizi", "tn_arabic"])
    slots = empty_slots()
    kind = rng.random()
    parts = [rng.choice(GREET[lang])]
    if kind < 0.45:  # profile statement
        intent = "profile_info"
        level = rng.choice(list(LEVEL))
        parts.append(rng.choice(LEVEL[level][lang]))
        slots["level"] = level
        if level in ("BAC", "BAC_OBTAINED") and rng.random() < 0.6:
            sec = rng.choice(list(SECTION))
            parts.append(SECTION[sec][lang])
            slots["bac_section"] = sec
            if rng.random() < 0.4:
                avg = rng.choice([11, 12.5, 13, 14.25, 15, 16.5, 17])
                parts.append({"fr": f"avec {avg} de moyenne", "tn_arabizi": f"b moyenne {avg}", "tn_arabic": f"بمعدل {avg}"}[lang])
                slots["average"] = avg
        for x in rng.sample(list(INTEREST), k=rng.choice([1, 2])):
            parts.append(rng.choice(LIKE[lang]).format(x=INTEREST[x][lang]))
            slots["interests"].append(x)
        if rng.random() < 0.35:
            ped = rng.choice(list(PEDAGOGY))
            parts.append(PEDAGOGY[ped][lang])
            slots["pedagogy"] = ped
        if rng.random() < 0.3:
            a, b = rng.sample(["prepa", "licence"], 2)
            parts.append({"fr": f"j'hésite entre {CYCLE[a]['fr']} et {CYCLE[b]['fr']}", "tn_arabizi": f"mhayer bin {CYCLE[a]['tn_arabizi']} w {CYCLE[b]['tn_arabizi']}",
                          "tn_arabic": f"محير بين {CYCLE[a]['tn_arabic']} و{CYCLE[b]['tn_arabic']}"}[lang])
            slots["considered"] = [a, b]
            intent = "orientation"
    elif kind < 0.75:
        intent = rng.choice(list(QUESTIONS))
        cyc = rng.choice(list(CYCLE))
        parts.append(rng.choice(QUESTIONS[intent][lang]).format(c=CYCLE[cyc][lang]))
    elif kind < 0.82:
        intent = "compare"
        a, b = rng.sample(list(CYCLE), 2)
        parts.append({"fr": f"quelle différence entre {CYCLE[a]['fr']} et {CYCLE[b]['fr']} ?", "tn_arabizi": f"chnowa el farq bin {CYCLE[a]['tn_arabizi']} w {CYCLE[b]['tn_arabizi']} ?",
                      "tn_arabic": f"شنوة الفرق بين {CYCLE[a]['tn_arabic']} و{CYCLE[b]['tn_arabic']}؟"}[lang])
        slots["considered"] = [a, b]
    else:
        intent = rng.choice(list(SIMPLE))
        parts = [rng.choice(SIMPLE[intent][lang])]
    sep = ", " if lang != "tn_arabic" else "، "
    text = sep.join(p for p in parts if p)
    if lang == "tn_arabizi" and rng.random() < 0.3:  # light code-switching noise
        text = text.replace("el ", rng.choice(["el ", "l ", "la "]), 1)
    answer = {"language": lang, "intent": intent, "slots": slots}
    return {"messages": nlu_messages(text) + [{"role": "assistant", "content": json.dumps(answer, ensure_ascii=False)}]}


# Placeholder values used to instantiate response templates such as "{program}" or "{when}".
FILL = {
    "program": ["Licence Big Data & Intelligence Artificielle", "Cycle Préparatoire Intégré (MP)", "Licence Génie Logiciel & Systèmes Intelligents",
                "Cycle Ingénieur Génie Informatique", "Master Professionnel Data Science"],
    "email": ["rim.gharbi@example.com", "ahmed.ben.ali@example.com", "candidat@example.tn"],
    "when": ["7 déc. 2026, 09:00", "12 janv. 2027, 14:00", "3 févr. 2027, 11:00"],
    "location": ["IIT Sfax — Bureau des admissions", "Visioconférence"],
    "facts": ["durée 3 ans, 6003 DT/an", "2 ans, 5004 DT/an, accès après le bac"],
    "id": ["1", "12", "37"],
    "n": ["8", "10", "11"],
}
# What a candidate might have typed before receiving the answer (the production prompt includes it).
USER_TURNS = {
    "tn_arabizi": ["aslema", "chnowa el formations elli 3andkom ?", "9adeh el frais ?", "nheb nsajel", "mrigel, w ba3d ?",
                   "3andi bac math w n7eb l'informatique", "ey", "chnowa nzid na3mel ?"],
    "tn_arabic": ["عسلامة", "شنوة التكوينات اللي عندكم؟", "قداش الفلوس؟", "نحب نسجل", "باهي، وبعد؟", "عندي باك رياضيات ونحب الإعلامية"],
}


def style_pairs(rng: random.Random) -> list[tuple[str, str, str]]:
    """(language, French draft, dialect target) pairs from the agent's own response templates."""
    import string

    pairs = []
    for by_lang in T.values():
        fr = by_lang.get("fr")
        if not fr:
            continue
        for lang in ("tn_arabizi", "tn_arabic"):
            target = by_lang.get(lang)
            if not target:
                continue
            fields = {f for _, f, _, _ in string.Formatter().parse(fr + target) if f}
            if not fields <= set(FILL):
                continue
            for _ in range(3 if fields else 1):
                values = {f: rng.choice(FILL[f]) for f in fields}
                pairs.append((lang, fr.format(**values), target.format(**values)))
    return list(dict.fromkeys(pairs))


def style_example(rng: random.Random, lang: str, draft: str, target: str) -> dict:
    messages = rewrite_messages(draft, lang, rng.choice(USER_TURNS[lang]), context="")
    return {"messages": messages + [{"role": "assistant", "content": target}]}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--n", type=int, default=3000)
    parser.add_argument("--seed", type=int, default=13)
    parser.add_argument("--style-repeat", type=int, default=4, help="oversampling of the (few) rewrite pairs")
    parser.add_argument("--out", default="finetune/data/train.jsonl")
    args = parser.parse_args()
    rng = random.Random(args.seed)

    # NLU: deduplicate on the user message, then split, so that no validation text is seen in training.
    nlu = {}
    for _ in range(args.n * 20):  # the generator's combinatorial space is finite: cap the attempts
        if len(nlu) >= args.n:
            break
        ex = nlu_example(rng)
        nlu.setdefault(ex["messages"][1]["content"], ex)
    nlu_rows = list(nlu.values())
    rng.shuffle(nlu_rows)
    cut = int(len(nlu_rows) * 0.95)

    # STYLE: few distinct pairs, so split the *pairs* first and only then oversample the training part.
    pairs = style_pairs(rng)
    rng.shuffle(pairs)
    pcut = max(1, int(len(pairs) * 0.9))
    style_train = [style_example(rng, *p) for p in pairs[:pcut] for _ in range(args.style_repeat)]
    style_valid = [style_example(rng, *p) for p in pairs[pcut:]]

    train = nlu_rows[:cut] + style_train
    valid = nlu_rows[cut:] + style_valid
    rng.shuffle(train)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in train) + "\n", encoding="utf-8")
    out.with_name("valid.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in valid) + "\n", encoding="utf-8")
    split = len(train)
    rows = train + valid
    print(f"{split} train / {len(rows) - split} valid examples -> {out.parent} "
          f"(NLU {cut}/{len(nlu_rows) - cut}, style pairs {pcut}/{len(pairs) - pcut})")


if __name__ == "__main__":
    main()
