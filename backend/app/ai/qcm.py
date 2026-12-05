"""Targeted, adaptive QCM generated before the admission interview.

The QCM mixes three blocks:
  * knowledge questions picked from the domains of the targeted program, with a
    difficulty adapted to the candidate's level and declared grade;
  * motivation questions (not scored, summarised for the interviewer);
  * support-needs questions (not scored, used to flag accompaniment needs).
When an LLM is configured, extra domain questions can be generated and validated
against the same JSON schema; the static bank is always the safety net.
"""

import random
from collections import defaultdict

# (domain, difficulty 1-3, question, choices, correct index, skill)
BANK: list[tuple[str, int, str, list[str], int, str]] = [
    # --- math ---
    ("math", 1, "Quelle est la dérivée de f(x) = 3x² + 2x ?", ["6x + 2", "3x + 2", "6x² + 2", "x³ + x²"], 0, "Dérivation"),
    ("math", 1, "Combien vaut log₁₀(1000) ?", ["2", "3", "10", "100"], 1, "Logarithmes"),
    ("math", 2, "La suite uₙ = 2ⁿ est :", ["arithmétique", "géométrique de raison 2", "constante", "bornée"], 1, "Suites"),
    ("math", 2, "La solution de 2x − 6 = 0 est :", ["x = −3", "x = 2", "x = 3", "x = 6"], 2, "Équations"),
    ("math", 2, "∫₀¹ 2x dx vaut :", ["0", "1", "2", "1/2"], 1, "Intégration"),
    ("math", 3, "Le déterminant de la matrice [[1, 2], [3, 4]] vaut :", ["−2", "2", "10", "−10"], 0, "Algèbre linéaire"),
    ("math", 3, "lim (sin x)/x quand x → 0 vaut :", ["0", "1", "∞", "n'existe pas"], 1, "Limites"),
    # --- physique ---
    ("physique", 1, "L'unité de la force dans le Système International est :", ["le joule", "le watt", "le newton", "le pascal"], 2, "Mécanique"),
    ("physique", 2, "Selon la loi d'Ohm, si U = 12 V et R = 4 Ω, alors I vaut :", ["3 A", "48 A", "0,33 A", "16 A"], 0, "Électricité"),
    ("physique", 2, "L'énergie cinétique d'un corps de masse m et de vitesse v est :", ["mv", "½mv²", "mgh", "m/v²"], 1, "Énergie"),
    ("physique", 3, "Deux résistances de 6 Ω en parallèle ont une résistance équivalente de :", ["12 Ω", "6 Ω", "3 Ω", "36 Ω"], 2, "Circuits"),
    # --- informatique ---
    ("informatique", 1, "Que produit `print(2 ** 3)` en Python ?", ["6", "8", "9", "23"], 1, "Programmation"),
    ("informatique", 1, "Le système binaire utilise les chiffres :", ["0 à 9", "0 et 1", "0 à F", "1 et 2"], 1, "Numération"),
    ("informatique", 2, "Quelle structure de données suit le principe LIFO ?", ["File", "Pile", "Arbre", "Graphe"], 1, "Structures de données"),
    ("informatique", 2, "La complexité d'une recherche dichotomique dans un tableau trié est :", ["O(n)", "O(log n)", "O(n²)", "O(1)"], 1, "Algorithmique"),
    ("informatique", 2, "En SQL, quelle clause filtre les lignes d'une requête ?", ["ORDER BY", "WHERE", "GROUP BY", "JOIN"], 1, "Bases de données"),
    ("informatique", 3, "En programmation orientée objet, l'héritage permet :", ["de chiffrer des données", "de réutiliser et spécialiser une classe", "d'accélérer le réseau", "de compiler plus vite"], 1, "POO"),
    ("informatique", 3, "Combien d'itérations fait `for i in range(2, 10, 3)` ?", ["2", "3", "4", "8"], 1, "Programmation"),
    # --- IA / data ---
    ("ia", 1, "Un modèle de langage comme ChatGPT est principalement entraîné à :", ["prédire le mot suivant", "trier des fichiers", "compresser des images", "gérer un réseau"], 0, "IA générative"),
    ("ia", 2, "Le sur-apprentissage (overfitting) signifie que le modèle :", ["généralise très bien", "mémorise les données d'entraînement et généralise mal", "n'apprend rien", "est trop petit"], 1, "Machine learning"),
    ("data", 1, "La moyenne de 4, 8 et 12 est :", ["6", "8", "10", "12"], 1, "Statistiques"),
    ("data", 2, "La médiane de la série 3, 7, 9, 15, 20 est :", ["7", "9", "10,8", "15"], 1, "Statistiques"),
    ("data", 3, "Dans une classification, la précision (precision) mesure :", ["VP / (VP + FP)", "VP / (VP + FN)", "(VP + VN) / total", "FP / total"], 0, "Évaluation de modèles"),
    # --- réseaux ---
    ("reseaux", 1, "Une adresse IPv4 est codée sur :", ["16 bits", "32 bits", "64 bits", "128 bits"], 1, "Réseaux"),
    ("reseaux", 2, "Quel protocole sécurise les échanges web ?", ["HTTP", "FTP", "HTTPS/TLS", "SMTP"], 2, "Sécurité"),
    ("reseaux", 2, "Le rôle principal d'un pare-feu est de :", ["filtrer le trafic réseau", "augmenter le débit", "stocker des mots de passe", "compiler du code"], 0, "Cybersécurité"),
    ("reseaux", 3, "Le masque /24 correspond à :", ["255.0.0.0", "255.255.0.0", "255.255.255.0", "255.255.255.255"], 2, "Adressage IP"),
    # --- électronique / robotique / énergie ---
    ("electronique", 1, "Un capteur sert à :", ["mesurer une grandeur physique", "stocker de l'énergie", "afficher une image", "relier deux réseaux"], 0, "Instrumentation"),
    ("electronique", 2, "Une carte Arduino est principalement :", ["un microcontrôleur programmable", "un disque dur", "un logiciel de dessin", "un routeur"], 0, "Systèmes embarqués"),
    ("electronique", 3, "Une porte logique ET (AND) renvoie 1 si :", ["au moins une entrée vaut 1", "toutes les entrées valent 1", "aucune entrée ne vaut 1", "les entrées sont différentes"], 1, "Logique"),
    ("robotique", 2, "Un actionneur dans un robot sert à :", ["percevoir l'environnement", "produire un mouvement", "stocker le programme", "communiquer en Wi-Fi"], 1, "Mécatronique"),
    ("energie", 1, "Laquelle de ces sources est renouvelable ?", ["Gaz naturel", "Charbon", "Solaire", "Pétrole"], 2, "Énergies"),
    ("energie", 2, "Un panneau photovoltaïque convertit :", ["la chaleur en électricité", "la lumière en électricité", "le vent en chaleur", "l'eau en hydrogène"], 1, "Photovoltaïque"),
    # --- mécanique / civil / industriel / chimie ---
    ("mecanique", 1, "Un engrenage permet principalement de :", ["transmettre un mouvement de rotation", "isoler un circuit", "mesurer la température", "filtrer l'air"], 0, "Transmission"),
    ("mecanique", 2, "La pression est définie comme :", ["force × surface", "force / surface", "masse / volume", "énergie / temps"], 1, "Mécanique des fluides"),
    ("civil", 1, "Le béton armé associe le béton et :", ["le bois", "l'acier", "le verre", "le plastique"], 1, "Matériaux"),
    ("civil", 2, "Une poutre en flexion est surtout sollicitée en :", ["traction et compression", "torsion uniquement", "cisaillement thermique", "vibration acoustique"], 0, "Résistance des matériaux"),
    ("industriel", 1, "Le « juste-à-temps » vise à :", ["augmenter les stocks", "produire uniquement ce qui est demandé", "travailler la nuit", "réduire les salaires"], 1, "Production"),
    ("industriel", 2, "Un diagramme de Gantt sert à :", ["planifier un projet", "dessiner une pièce", "calculer un salaire", "mesurer un débit"], 0, "Gestion de projet"),
    ("chimie", 1, "Le pH d'une solution neutre à 25 °C vaut :", ["0", "7", "10", "14"], 1, "Chimie"),
    ("chimie", 2, "Une réaction exothermique :", ["absorbe de la chaleur", "libère de la chaleur", "ne change pas la température", "produit toujours un gaz"], 1, "Thermochimie"),
    # --- architecture ---
    ("architecture", 1, "Un plan à l'échelle 1/100 signifie que 1 cm sur le plan représente :", ["1 m", "10 m", "1 cm", "100 m"], 0, "Échelles"),
    ("architecture", 2, "L'orientation sud d'un bâtiment en Tunisie favorise surtout :", ["l'apport solaire maîtrisé", "l'humidité", "le bruit", "l'obscurité"], 0, "Conception bioclimatique"),
    # --- business ---
    ("business", 1, "Le chiffre d'affaires correspond :", ["au bénéfice net", "au total des ventes", "aux dettes", "aux salaires"], 1, "Gestion"),
    ("business", 1, "Le marketing mix (4P) comprend Produit, Prix, Place et :", ["Profit", "Promotion", "Personnel", "Process"], 1, "Marketing"),
    ("business", 2, "Si un produit coûte 80 DT et se vend 100 DT, la marge sur le prix de vente est :", ["20 %", "25 %", "80 %", "10 %"], 0, "Finance"),
    ("business", 3, "Un business plan sert principalement à :", ["recruter des stagiaires", "présenter et chiffrer un projet d'entreprise", "faire la comptabilité annuelle", "déclarer la TVA"], 1, "Entrepreneuriat"),
    # --- logique (tous profils) ---
    ("logique", 1, "Quel nombre complète la suite 2, 4, 8, 16, … ?", ["18", "24", "32", "64"], 2, "Raisonnement"),
    ("logique", 2, "Si tous les A sont B et certains B sont C, alors :", ["tous les A sont C", "certains A sont peut-être C", "aucun A n'est C", "tous les C sont A"], 1, "Logique"),
    ("logique", 2, "Un article à 50 DT est soldé de 20 %. Son nouveau prix est :", ["30 DT", "40 DT", "45 DT", "10 DT"], 1, "Calcul"),
]

MOTIVATION_QUESTIONS = [
    {
        "id": "mot-1",
        "question": "Qu'est-ce qui vous motive le plus dans cette formation ?",
        "choices": ["Le métier visé et les débouchés", "La passion pour les matières", "Le conseil de ma famille / mes amis", "Je ne suis pas encore sûr(e)"],
        "skill": "Motivation",
    },
    {
        "id": "mot-2",
        "question": "Avez-vous déjà réalisé un projet personnel lié au domaine (club, projet, stage, formation en ligne) ?",
        "choices": ["Oui, plusieurs", "Oui, un", "Non, mais j'aimerais", "Non"],
        "skill": "Engagement",
    },
]
SUPPORT_QUESTION = {
    "id": "sup-1",
    "question": "De quel accompagnement pensez-vous avoir besoin pendant la première année ?",
    "choices": ["Mise à niveau en mathématiques", "Méthodes de travail / organisation", "Langues (français / anglais)", "Aucun en particulier"],
    "skill": "Besoins d'accompagnement",
}

CYCLE_DEFAULT_DOMAINS = {
    "PREPA": ["math", "physique", "informatique"],
    "LICENCE": ["informatique", "math", "logique"],
    "INGENIEUR": ["math", "informatique", "physique"],
    "MASTER": ["informatique", "industriel"],
    "ARCHITECTURE": ["architecture", "math", "logique"],
    "ISB": ["business", "logique", "math"],
    "ISB_MASTER": ["business", "logique"],
}


def target_difficulty(level: str | None, average: float | None) -> int:
    base = {"BAC": 1, "BAC_OBTAINED": 1, "PREPA": 2, "LICENCE": 2, "MASTER": 3}.get(level or "", 1)
    if average is not None:
        if average >= 15:
            base += 1
        elif average < 11:
            base -= 1
    return max(1, min(3, base))


def generate_qcm(program_cycle: str, program_tags: list[str], profile: dict, n_knowledge: int = 8, seed: int | None = None) -> list[dict]:
    rng = random.Random(seed)
    domains = [t for t in program_tags if any(q[0] == t for q in BANK)]
    for d in CYCLE_DEFAULT_DOMAINS.get(program_cycle, ["logique"]):
        if d not in domains:
            domains.append(d)
    if "logique" not in domains:
        domains.append("logique")
    difficulty = target_difficulty(profile.get("level"), profile.get("average"))

    by_domain: dict[str, list[tuple]] = defaultdict(list)
    for q in BANK:
        if q[0] in domains:
            by_domain[q[0]].append(q)
    for d in by_domain:
        # Closest difficulty first, random among equals.
        by_domain[d].sort(key=lambda q: (abs(q[1] - difficulty), rng.random()))

    picked: list[tuple] = []
    # Round-robin over domains, primary program domains first.
    while len(picked) < n_knowledge and any(by_domain.values()):
        for d in domains:
            if by_domain.get(d) and len(picked) < n_knowledge:
                picked.append(by_domain[d].pop(0))

    questions = []
    for i, (domain, diff, text, choices, correct, skill) in enumerate(picked, start=1):
        questions.append(
            {
                "id": f"k-{i}",
                "type": "knowledge",
                "domain": domain,
                "difficulty": diff,
                "skill": skill,
                "question": text,
                "choices": choices,
                "answer_index": correct,
            }
        )
    questions += [{**q, "type": "motivation"} for q in MOTIVATION_QUESTIONS]
    questions.append({**SUPPORT_QUESTION, "type": "support"})
    return questions


def public_questions(questions: list[dict]) -> list[dict]:
    """Strip correct answers before sending the QCM to the candidate."""
    return [{k: v for k, v in q.items() if k != "answer_index"} for q in questions]


def grade_qcm(questions: list[dict], answers: dict[str, int]) -> dict:
    per_domain: dict[str, list[int]] = defaultdict(list)
    details = []
    knowledge_total = knowledge_ok = 0
    weighted_ok = weighted_total = 0.0
    motivations, support = [], []
    for q in questions:
        given = answers.get(q["id"])
        if q["type"] == "knowledge":
            ok = given is not None and int(given) == q["answer_index"]
            knowledge_total += 1
            knowledge_ok += int(ok)
            weighted_total += q["difficulty"]
            weighted_ok += q["difficulty"] * int(ok)
            per_domain[q["domain"]].append(int(ok))
            details.append({"id": q["id"], "skill": q["skill"], "domain": q["domain"], "correct": ok})
        elif given is not None and 0 <= int(given) < len(q["choices"]):
            (motivations if q["type"] == "motivation" else support).append(
                {"question": q["question"], "answer": q["choices"][int(given)]}
            )

    score = round(100 * weighted_ok / weighted_total, 1) if weighted_total else 0.0
    domain_scores = {d: round(100 * sum(v) / len(v)) for d, v in per_domain.items()}
    strengths = [d for d, s in domain_scores.items() if s >= 70]
    weaknesses = [d for d, s in domain_scores.items() if s < 50]

    to_explore = [f"Vérifier les bases en {d} (score {domain_scores[d]} %)." for d in weaknesses]
    for m in motivations:
        if "pas encore sûr" in m["answer"] or "famille" in m["answer"]:
            to_explore.append("Motivation à approfondir : le choix semble peu affirmé ou influencé par l'entourage.")
    for s in support:
        if "Aucun" not in s["answer"]:
            to_explore.append(f"Besoin d'accompagnement déclaré : {s['answer'].lower()}.")

    level = "solide" if score >= 70 else "intermédiaire" if score >= 45 else "fragile"
    summary = (
        f"Score pondéré {score}/100 ({knowledge_ok}/{knowledge_total} bonnes réponses) — niveau {level}. "
        + (f"Points forts : {', '.join(strengths)}. " if strengths else "")
        + (f"Points faibles : {', '.join(weaknesses)}. " if weaknesses else "")
        + (f"Motivation principale : {motivations[0]['answer'].lower()}." if motivations else "")
    )
    return {
        "score": score,
        "correct": knowledge_ok,
        "total": knowledge_total,
        "level": level,
        "domain_scores": domain_scores,
        "strengths": strengths,
        "weaknesses": weaknesses,
        "motivations": motivations,
        "support_needs": support,
        "points_to_explore": to_explore,
        "summary": summary,
        "details": details,
    }
