"""Text normalisation shared by NLU, embeddings and evaluation.

Tunisian users mix French, Tunisian Arabic (Derja) in Arabic script and Arabizi
(Derja written with Latin letters and digits: 3=ع, 7=ح, 9=ق, 5=خ, 2=ء). We map the
three writing systems to a shared canonical vocabulary ("concepts") so that the
rest of the pipeline (intent detection, profile extraction, retrieval) can reason
on one representation.
"""

import re
import unicodedata

_ARABIC_RE = re.compile(r"[؀-ۿ]")
_LATIN_RE = re.compile(r"[A-Za-zÀ-ÿ]")
_TOKEN_RE = re.compile(r"[\w']+", re.UNICODE)
_ARABIC_DIACRITICS = re.compile(r"[ً-ْٰـ]")


def strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")


def normalize_arabic(text: str) -> str:
    text = _ARABIC_DIACRITICS.sub("", text)
    return (
        text.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ة", "ه").replace("ى", "ي")
    )


def basic_normalize(text: str) -> str:
    text = normalize_arabic(text.lower())
    text = strip_accents(text) if not _ARABIC_RE.search(text) else text
    text = text.replace("’", "'")
    return re.sub(r"\s+", " ", text).strip()


def tokens(text: str) -> list[str]:
    return _TOKEN_RE.findall(basic_normalize(text))


def script_ratio(text: str) -> tuple[float, float]:
    ar = len(_ARABIC_RE.findall(text))
    la = len(_LATIN_RE.findall(text))
    total = max(ar + la, 1)
    return ar / total, la / total


# ---------------------------------------------------------------------------
# Multilingual lexicon: surface form (FR / Arabizi / Derja / MSA / EN) -> concept.
# Prefix matching is used for Latin forms ending with "*".
# ---------------------------------------------------------------------------
LEXICON: dict[str, list[str]] = {
    # --- domains / subjects ---
    "math": ["math*", "maths", "mathematique*", "algebre", "analyse", "riyadh*", "رياضيات", "الرياضيات", "ماط", "الماط"],
    "physique": ["physique*", "physics", "fizik*", "فيزياء", "الفيزياء", "فيزيك"],
    "informatique": [
        "info", "informatique*", "programmation", "programmer", "coder", "code", "codage", "developpe*", "developpeur*",
        "logiciel*", "software", "web", "mobile", "app", "application*", "computer", "it", "programming",
        "e3lemia", "e3lamia", "i3lamia", "برمجة", "البرمجة", "اعلامية", "الاعلامية", "إعلامية", "انفورماتيك", "الكود", "كود",
    ],
    "ia": [
        "ia", "ai", "intelligence", "artificielle", "machine", "learning", "deep", "chatgpt", "llm", "robot_ia",
        "ذكاء", "الذكاء", "اصطناعي", "الاصطناعي",
    ],
    "data": ["data", "donnees", "big", "statistique*", "datascience", "analyse_donnees", "بيانات", "البيانات", "داتا"],
    "reseaux": ["reseau*", "network*", "cyber*", "securite", "hacking", "hacker", "cloud", "telecom*", "شبكات", "الشبكات", "سيبر*", "امن"],
    "electronique": ["electronique", "electrique", "electricite", "كهرباء", "الكهرباء", "embarque*", "iot", "arduino", "capteur*", "الكترونيك", "الالكترونيك", "كهرباء"],
    "robotique": ["robot*", "mecatronique", "automatisme*", "automatique", "روبوت*", "ميكاترونيك"],
    "energie": ["energie*", "renouvelable*", "solaire", "شمسية", "الشمسية", "photovoltaique", "طاقة", "الطاقة", "طاقات"],
    "mecanique": ["mecanique", "mecanik", "moteur*", "auto", "voiture*", "cao", "ميكانيك", "الميكانيك", "ميكانيكا"],
    "civil": ["civil", "civile", "مدنية", "المدنية", "construction", "batiment*", "btp", "chantier*", "beton", "بناء", "البناء", "سيفيل"],
    "industriel": ["industriel*", "industrie", "logistique", "production", "qualite", "supply", "صناعي", "صناعة"],
    "chimie": ["chimie", "chimique", "procedes", "procede", "chemistry", "كيمياء", "الكيمياء"],
    "architecture": ["architecture", "architecte", "design", "dessin", "معمار", "هندسة_معمارية", "ارشيتكت"],
    "business": [
        "business", "gestion", "management", "marketing", "finance*", "comptab*", "commerce", "entreprise*", "entrepreneur*",
        "economie", "eco", "startup", "vente*", "تجارة", "التجارة", "تصرف", "التصرف", "اقتصاد", "مشروع", "بيزنس",
    ],
    # --- programs / cycles ---
    "prepa": ["prepa*", "preparatoire*", "cpi", "بريبا", "تحضيري", "التحضيري", "تحضيرية"],
    "licence": ["licence*", "license", "bachelor", "lisans", "ليسانس", "الليسانس", "اجازة", "الاجازة"],
    "ingenieur": ["ingenieur*", "ingenierie", "engineer*", "engineering", "mohandes", "mouhandes", "mhandes", "مهندس", "هندسة", "الهندسة"],
    "master": ["master*", "mastere", "ماجستير", "ماستر"],
    "isb": ["isb"],
    "iit": ["iit"],
    # --- levels / sections ---
    "bac": ["bac", "baccalaureat", "terminale", "lycee*", "lyceen*", "باك", "الباك", "بكالوريا", "الباكالوريا", "معهد"],
    "section_math": ["bac_math", "math_section"],
    "section_sciences": ["sciences", "experimentale*", "exp", "science", "علوم", "تجريبية"],
    "section_technique": ["technique", "tech", "تقنية", "التقنية"],
    "section_eco": ["eco_gestion", "economie_gestion", "اقتصاد_وتصرف"],
    "section_lettres": ["lettres", "litteraire", "اداب", "الاداب"],
    "etudiant": ["etudiant*", "etudie", "fac", "faculte", "universite", "nakra", "nekra", "نقرا", "طالب", "الجامعة", "nakri"],
    # --- preferences ---
    "pratique": ["pratique*", "concret*", "terrain", "pratik", "tatbi9i", "tatbiqi", "تطبيقي", "تطبيق", "عملي", "hands"],
    "theorique": ["theorique*", "theorie", "abstrait", "intensif", "نظري"],
    "progressive": ["progressive*", "progressif", "etape", "doucement", "بالشوية", "شوية_بشوية"],
    "court": ["court*", "rapide*", "vite", "3_ans", "fissa", "فيسع"],
    "anglais": ["anglais", "english", "انجليزي", "انقليزية"],
    # --- intents ---
    "prix": [
        "prix", "tarif*", "frais", "cout*", "coute", "budget", "cher", "payer", "paiement", "flous", "9adech", "qadech",
        "kadech", "9addech", "price", "fees", "سوم", "السوم", "قداش", "فلوس", "الفلوس", "معاليم", "المعاليم", "دفع", "ثمن", "تكاليف", "تكلفة", "رسوم", "الرسوم", "fees", "tuition", "cost",
    ],
    "bourse": ["bourse*", "منحة", "منح", "scholarship*", "reduction"],
    "formations": ["formations", "programmes", "parcours", "filieres", "specialites", "التكوينات", "الشعب", "الاختصاصات", "programs", "courses", "majors"],
    "question": ["chnowa", "chnoua", "chniya", "chnia", "quelles", "quels", "quelle", "quel", "what", "which", "شنية", "شنوة", "ماهي", "ماذا", "wach", "fama", "famma"],
    "savoir": ["na3ref", "n3ref", "nefhem", "nfhem", "savoir", "connaitre", "know", "نعرف", "نفهم", "comprendre", "info*"],
    "admission": [
        "admission", "condition*", "prerequis", "acces", "admis", "dossier", "criteres", "chrout", "chorout", "شروط", "الشروط",
        "قبول", "القبول", "requirements",
    ],
    "inscription": [
        "inscri*", "preinscri*", "candidat*", "postuler", "s'inscrire", "inscrire", "nsajel", "tsajel", "nesajel", "nsajjel",
        "inchri*", "register", "apply", "نسجل", "التسجيل", "تسجيل", "نترسم", "nitrasem", "ntrassem",
    ],
    "orientation": [
        "orientation", "orienter", "oriente", "conseil*", "conseiller", "choisir", "choix", "hesite", "hesiter", "aide",
        "aider", "recommand*", "quoi_faire", "nkhtar", "nekhtar", "ne5tar", "nkhayer", "mhayer", "m7ayer", "mhayra",
        "متردد", "محير", "نختار", "توجيه", "التوجيه", "عاوني", "3aweni", "3awenni", "advise", "help",
    ],
    "comparer": ["compar*", "difference*", "versus", "vs", "mieux", "ou_bien", "farq", "فرق", "الفرق", "خير", "khir", "a7sen", "ahsen", "احسن"],
    "qcm": ["qcm", "quiz", "test", "examen", "evaluation", "imti7an", "امتحان", "اختبار"],
    "rdv": ["rdv", "rendez*", "entretien*", "creneau*", "meeting", "rendezvous", "maw3ed", "mow3ed", "موعد", "مقابلة"],
    "humain": ["humain", "conseiller_humain", "personne", "responsable", "agent", "parler_a", "appeler", "telephone", "nkalem", "بشر", "مسؤول", "human"],
    "debouches": ["debouche*", "metier*", "carriere*", "emploi*", "travail", "job*", "khedma", "5edma", "خدمة", "الخدمة", "career", "salaire"],
    "duree": ["duree", "combien_annees", "annees", "ans", "9adech_3am", "sne", "snin", "سنين", "سنوات", "مدة"],
    "salut": [
        "bonjour", "salut", "bonsoir", "hello", "hi", "coucou", "aslema", "3aslema", "salam", "ahla", "ahlan", "marhba",
        "عسلامة", "السلام", "سلام", "اهلا", "مرحبا",
    ],
    "merci": ["merci", "thanks", "thank", "ya3tik", "yaatik", "saha", "barcha_merci", "يعطيك", "شكرا", "مرسي", "bye", "beslema", "بالسلامة"],
    "oui": ["oui", "ouais", "ok", "okay", "d'accord", "dac", "yes", "ey", "eyh", "ih", "behi", "bahi", "mriguel", "اي", "ايه", "باهي", "نعم", "واخا"],
    "non": ["non", "no", "nope", "la2", "lala", "لا", "لالا"],
    "aimer": ["aime", "adore", "passionne*", "kif*", "interesse*", "n7eb", "nheb", "nhib", "n7ib", "nhebb", "yo3jebni", "نحب", "يعجبني", "like", "love"],
    "detester": ["deteste", "nkrah", "nekreh", "n9rah", "نكره", "hate"],
}

# Tunisian markers (both scripts) used by the language detector.
TN_LATIN_MARKERS = {
    "n7eb", "nheb", "nhib", "n7ib", "barcha", "barsha", "chnowa", "chnowwa", "chneya", "chniya", "chnia", "bech", "besh",
    "taw", "tawa", "yesser", "yasser", "kifech", "kifeh", "3lech", "aleh", "najem", "nejem", "nnajem", "mouch", "mich",
    "famma", "fama", "ena", "enti", "inti", "nekra", "nakra", "9rit", "qrit", "sahbi", "bahi", "behi", "ya3tik", "aslema",
    "3aslema", "chkoun", "wa9tech", "9adech", "qadech", "flous", "nheb", "nkhtar", "nekhtar", "mhayer", "m7ayer", "fel",
    "mta3", "mte3", "mtaa", "illi", "elli", "w", "ama", "amma", "3andi", "andi", "3lik", "3ana", "nchallah", "inchallah",
    "wala", "walla", "kima", "kifeh", "nchouf", "chouf", "yezzi", "brabi", "brabbi", "3aweni", "khedma", "5edma",
    "tsajel", "nsajel", "nitrasem", "behi", "mriguel", "chwaya", "chwia", "9a3ed", "qa3ed", "lezem", "lazem", "n3ref",
    "na3ref", "ta3ref", "3ammi", "ya", "fil", "bel", "ki", "kifech", "chbik", "eyh", "ey", "la2",
}
TN_ARABIC_MARKERS = {
    "نحب", "برشا", "شنوة", "شنية", "باش", "توا", "ياسر", "كيفاش", "علاش", "نجم", "موش", "فما", "انا", "نقرا", "قريت",
    "صاحبي", "باهي", "يعطيك", "عسلامة", "شكون", "قداش", "فلوس", "متاع", "اللي", "اما", "عندي", "نشوف", "يزي", "برب",
    "حاجة", "مازلت", "نخدم", "خدمة", "زادة", "زاده", "كي", "هكا", "هاذا", "هاذي", "بالحق", "نسجل", "لازم", "نعرف",
}
FR_MARKERS = {
    "je", "j'ai", "le", "la", "les", "est", "pour", "des", "une", "un", "du", "de", "et", "que", "quel", "quelle", "quels",
    "quelles", "bonjour", "voudrais", "veux", "suis", "mon", "ma", "mes", "vous", "pouvez", "comment", "combien",
    "quoi", "avec", "dans", "sur", "pas", "plus", "faire", "aime", "entre", "mais", "aussi", "c'est", "il", "elle", "qui",
}
EN_MARKERS = {"i", "the", "is", "what", "which", "how", "much", "want", "would", "like", "my", "and", "you", "can", "do", "are", "about"}
MSA_MARKERS = {"كم", "تبلغ", "تكاليف", "الدراسة", "ماذا", "هل", "هي", "ماهي", "الى", "إلى", "عن", "أن", "لكن", "جدا", "أيضا", "ايضا", "الدراسة", "التي", "الذي", "أريد", "اريد", "كيف", "لماذا", "هذا", "هذه", "يمكن", "ليس", "لدي", "أود", "اود"}

_EXACT: dict[str, set[str]] = {}
_PREFIX: list[tuple[str, str]] = []
for _concept, _forms in LEXICON.items():
    for _form in _forms:
        _form_n = basic_normalize(_form)
        if _form_n.endswith("*"):
            _PREFIX.append((_form_n[:-1], _concept))
        else:
            _EXACT.setdefault(_form_n, set()).add(_concept)

_MULTIWORD = {
    "hesite entre": "orientation",
    "je ne sais pas": "orientation",
    "ne sais pas quoi": "orientation",
    "ma na3rech": "orientation",
    "manich 3aref": "orientation",
    "ma n3arech": "orientation",
    "ما نعرفش": "orientation",
    "مانيش عارف": "orientation",
    "intelligence artificielle": "ia",
    "big data": "data",
    "data science": "data",
    "sciences experimentales": "section_sciences",
    "bac math": "section_math",
    "bac maths": "section_math",
    "bac mathematiques": "section_math",
    "section math": "section_math",
    "bac info": "section_informatique",
    "bac informatique": "section_informatique",
    "section info": "section_informatique",
    "bac sciences": "section_sciences",
    "bac science": "section_sciences",
    "bac technique": "section_technique",
    "bac eco": "section_eco",
    "economie et gestion": "section_eco",
    "economie gestion": "section_eco",
    "eco gestion": "section_eco",
    "bac lettres": "section_lettres",
    "باك رياضيات": "section_math",
    "باك علوم": "section_sciences",
    "باك اعلامية": "section_informatique",
    "باك تقنية": "section_technique",
    "باك اقتصاد": "section_eco",
    "rendez vous": "rdv",
    "combien d'annees": "duree",
    "combien de temps": "duree",
    "combien d'ans": "duree",
    "combien coute": "prix",
    "parler a un conseiller": "humain",
    "parler avec un conseiller": "humain",
    "parler a un responsable": "humain",
    "genie informatique": "ingenieur",
    "vie etudiante": "vie_etudiante",
    "un humain": "humain",
    "une personne": "humain",
    "conseiller humain": "humain",
    "parler a quelqu'un": "humain",
    "parler avec quelqu'un": "humain",
    "nheb nkalem": "humain",
    "n7eb nkalem": "humain",
    "nkalem 3abd": "humain",
    "genie logiciel": "informatique",
    "genie civil": "civil",
    "genie mecanique": "mecanique",
    "genie industriel": "industriel",
    "genie des procedes": "chimie",
    "systemes embarques": "electronique",
    "energies renouvelables": "energie",
    "cycle ingenieur": "ingenieur",
    "cycle preparatoire": "prepa",
    "ki nekmel": "progressive",
    "voie pratique": "pratique",
    "pas trop theorique": "pratique",
    "mouch theorique": "pratique",
}


def concepts(text: str) -> list[str]:
    """Return the ordered list of lexicon concepts found in a message (with duplicates removed)."""
    norm = basic_normalize(text)
    found: list[str] = []
    for phrase, concept in _MULTIWORD.items():
        if phrase in norm:
            found.append(concept)
    raw_tokens = _TOKEN_RE.findall(norm)
    split_tokens: list[str] = []
    for tok in raw_tokens:
        split_tokens.append(tok)
        if "'" in tok:
            split_tokens.extend(p for p in tok.split("'") if len(p) > 1)
    for tok in split_tokens:
        hit = _EXACT.get(tok)
        if not hit and _ARABIC_RE.search(tok):
            # Arabic clitics: "و" (and), "ال" (the), "بال/وال/فال/لل" prefixes.
            for prefix in ("وال", "بال", "فال", "لل", "و", "ب", "ف", "ل", "ال"):
                if tok.startswith(prefix) and len(tok) - len(prefix) >= 3:
                    hit = _EXACT.get(tok[len(prefix):]) or _EXACT.get("ال" + tok[len(prefix):])
                    if hit:
                        break
        if hit:
            found.extend(sorted(hit))
            continue
        for prefix, concept in _PREFIX:
            if len(tok) >= len(prefix) and tok.startswith(prefix):
                found.append(concept)
                break
    seen: set[str] = set()
    return [c for c in found if not (c in seen or seen.add(c))]


def expand_query(text: str) -> str:
    """Append canonical French concepts to a query so lexical/hash retrieval works across languages."""
    extra = {
        "math": "mathématiques",
        "informatique": "informatique logiciel programmation",
        "ia": "intelligence artificielle",
        "data": "big data données",
        "reseaux": "réseaux cybersécurité",
        "electronique": "systèmes embarqués électronique iot",
        "robotique": "mécatronique robotique",
        "energie": "énergies renouvelables",
        "mecanique": "génie mécanique",
        "civil": "génie civil",
        "industriel": "génie industriel",
        "chimie": "génie des procédés",
        "architecture": "architecture",
        "business": "business gestion management isb",
        "prepa": "cycle préparatoire prépa",
        "licence": "licence",
        "ingenieur": "cycle ingénieur filière",
        "master": "mastère",
        "prix": "frais tarif scolarité inscription",
        "bourse": "bourses d'études réduction",
        "vie_etudiante": "vie étudiante clubs activités",
        "admission": "pré-requis admission conditions",
        "inscription": "préinscription inscription procédure",
        "debouches": "débouchés métiers compétences",
        "duree": "durée années",
        "rdv": "entretien rendez-vous",
    }
    add = " ".join(extra[c] for c in concepts(text) if c in extra)
    return f"{text} {add}".strip()
