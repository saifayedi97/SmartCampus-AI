"""Database bootstrap: schema, official IIT catalogue, demo ISB catalogue, accounts, interview slots, RAG index.

Usage:  python -m app.seed            (idempotent)
        python -m app.seed --reset    (drop everything and rebuild)
"""

import sys
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import inspect, select, text
from sqlalchemy.orm import Session

from app.ai.rag import ingest_all
from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
from app.models import AppointmentSlot, Institution, Program, TuitionFee, User

IIT_URL = "https://iit.tn"
ALL_BACS = ["BAC_MATH", "BAC_SCIENCES", "BAC_INFO", "BAC_ECO", "BAC_TECHNIQUE"]
SCI_BACS = ["BAC_MATH", "BAC_SCIENCES", "BAC_INFO", "BAC_TECHNIQUE"]
ENG_ENTRY = ["PREPA", "LICENCE", "MASTER"]
IIT_TERMS = "{m} DT/mois sur 9 mois (indicatif, 1re année) + droit d'inscription 800 DT ; réduction 5 % si paiement total à l'inscription ; +5 %/an à partir de la 2e année"

# code, title, cycle, years, tags, entry, pedagogy, monthly fee (DT), slug, description, requirements, careers
IIT_PROGRAMS = [
    ("IIT-LIC-GLSI", "Licence Génie Logiciel & Systèmes Intelligents", "LICENCE", 3, ["informatique", "ia"], ALL_BACS, "pratique", 667,
     "genie-logiciel-systemes-intelligents",
     "Licence en informatique orientée conception, développement, test et déploiement d'applications web, mobiles et cloud, intégrant le développement d'applications intelligentes et l'apprentissage par projets. Enseignée en français ou en anglais.",
     "Baccalauréat Mathématiques, Sciences, Informatique, Économie & Gestion ou Technique.",
     "Développeur web/mobile, ingénieur DevOps, développeur d'applications intelligentes ; passerelle vers le cycle ingénieur IIT."),
    ("IIT-LIC-BIGDATA", "Licence Big Data & Intelligence Artificielle", "LICENCE", 3, ["data", "ia", "informatique", "math"], ALL_BACS, "pratique", 667,
     "big-data-et-analyse-de-donnees",
     "Former des spécialistes capables de collecter, analyser et valoriser les données : programmation Python, data engineering, machine learning, deep learning, computer vision, cloud et MLOps.",
     "Baccalauréat Mathématiques, Sciences, Informatique, Économie & Gestion ou Technique.",
     "Data analyst, data engineer, développeur IA, spécialiste BI ; passerelle vers le cycle ingénieur IIT."),
    ("IIT-LIC-CYBER", "Licence Réseaux & Cybersécurité", "LICENCE", 3, ["reseaux", "informatique"], ALL_BACS, "pratique", 667,
     "reseaux-et-cybersecurite",
     "Licence en informatique centrée sur l'administration des réseaux, le cloud et la sécurité des systèmes d'information.",
     "Baccalauréat Mathématiques, Sciences, Informatique, Économie & Gestion ou Technique.",
     "Administrateur systèmes et réseaux, analyste SOC, technicien cloud et cybersécurité."),
    ("IIT-LIC-IOT", "Licence Systèmes Embarqués & Internet des Objets (IoT)", "LICENCE", 3, ["electronique", "informatique", "robotique"], ALL_BACS, "pratique", 667,
     "systemes-embarques-internet-des-objets-iot",
     "Licence en informatique dédiée à la conception de systèmes embarqués, objets connectés et solutions IoT.",
     "Baccalauréat Mathématiques, Sciences, Informatique, Économie & Gestion ou Technique.",
     "Développeur embarqué, intégrateur IoT, technicien systèmes connectés."),
    ("IIT-LIC-MECA", "Licence Mécatronique & Systèmes Intelligents", "LICENCE", 3, ["robotique", "electronique", "mecanique", "ia"], SCI_BACS, "pratique", 567,
     "licence-en-mecatronique-systemes-intelligents",
     "Licence associant mécanique, électronique, automatisme, robotique et intelligence artificielle appliquée.",
     "Baccalauréat Mathématiques, Sciences, Informatique ou Technique.",
     "Technicien supérieur en mécatronique, robotique industrielle, automatisme."),
    ("IIT-LIC-ENR", "Licence Systèmes Électriques Intelligents & Énergies Renouvelables", "LICENCE", 3, ["energie", "electronique", "physique"], SCI_BACS, "pratique", 567,
     "licence-en-systemes-electriques-intelligents-energies-renouvelables",
     "Licence sur les réseaux électriques intelligents, le photovoltaïque, l'éolien et l'efficacité énergétique.",
     "Baccalauréat Mathématiques, Sciences, Informatique ou Technique.",
     "Technicien en énergies renouvelables, installateur photovoltaïque, gestionnaire énergie."),
    ("IIT-PREPA", "Cycle Préparatoire Intégré (MP)", "PREPA", 2, ["math", "physique", "informatique"], SCI_BACS, "theorique", 556,
     "prepa",
     "Classes préparatoires intégrées : formation scientifique solide (analyse, algèbre, physique, chimie, informatique, sciences et techniques de l'ingénieur) avec un encadrement rigoureux, qui demande travail et endurance.",
     "Baccalauréat scientifique (Mathématiques, Sciences expérimentales, Informatique ou Technique).",
     "Accès au cycle ingénieur de l'IIT (génie informatique, civil, mécanique, industriel, procédés)."),
    ("IIT-ING-INFO", "Cycle Ingénieur en Génie Informatique", "INGENIEUR", 3, ["informatique", "ia", "data", "reseaux"], ENG_ENTRY, "equilibre", 778,
     "filieres-ingenieur/genie-informatique-2",
     "Diplôme d'ingénieur en génie informatique (accrédité EURO-INF) : génie logiciel, IA, data, cloud, réseaux et cybersécurité.",
     "Admission sur dossier (Prépa, Licence ou Mastère) suivie d'un entretien de validation et d'un test d'admission.",
     "Ingénieur logiciel, architecte cloud, ingénieur IA/data, chef de projet IT."),
    ("IIT-ING-CIVIL", "Cycle Ingénieur en Génie Civil", "INGENIEUR", 3, ["civil", "physique"], ENG_ENTRY, "equilibre", 556,
     "filieres-ingenieur/genie-civil",
     "Diplôme d'ingénieur en génie civil : structures, matériaux, géotechnique, hydraulique et gestion de chantiers.",
     "Admission sur dossier (Prépa, Licence ou Mastère) suivie d'un entretien de validation et d'un test d'admission.",
     "Ingénieur structures, conducteur de travaux, bureau d'études BTP."),
    ("IIT-ING-MECA", "Cycle Ingénieur en Génie Mécanique", "INGENIEUR", 3, ["mecanique", "robotique", "physique"], ENG_ENTRY, "equilibre", 611,
     "filieres-ingenieur/genie-mecanique-2",
     "Diplôme d'ingénieur en génie mécanique : conception, fabrication, énergétique et mécatronique.",
     "Admission sur dossier (Prépa, Licence ou Mastère) suivie d'un entretien de validation et d'un test d'admission.",
     "Ingénieur conception, production, maintenance industrielle."),
    ("IIT-ING-INDUS", "Cycle Ingénieur en Génie Industriel", "INGENIEUR", 3, ["industriel", "mecanique", "business"], ENG_ENTRY, "equilibre", 611,
     "filieres-ingenieur/genie-industriel-2",
     "Diplôme d'ingénieur en génie industriel : production, logistique, qualité et pilotage de la performance.",
     "Admission sur dossier (Prépa, Licence ou Mastère) suivie d'un entretien de validation et d'un test d'admission.",
     "Ingénieur méthodes, logistique, qualité, supply chain."),
    ("IIT-ING-PROC", "Cycle Ingénieur en Génie des Procédés", "INGENIEUR", 3, ["chimie", "physique", "energie"], ENG_ENTRY, "equilibre", 611,
     "genie-des-procedes",
     "Diplôme d'ingénieur en génie des procédés : transformation de la matière, chimie industrielle, environnement et énergie.",
     "Admission sur dossier (Prépa, Licence ou Mastère) suivie d'un entretien de validation et d'un test d'admission.",
     "Ingénieur procédés, environnement, industrie chimique et agroalimentaire."),
    ("IIT-MAST-I40", "Mastère Industrie 4.0", "MASTER", 2, ["industriel", "informatique", "electronique"], ["LICENCE", "MASTER"], "pratique", 556,
     "mastere",
     "Mastère formant des experts de l'usine du futur : IoT, systèmes cyber-physiques, réalité virtuelle/augmentée, cloud, big data, avec une forte implication des industriels et un FabLab.",
     "Licence.",
     "Chef de projet Industrie 4.0, ingénieur systèmes cyber-physiques."),
    ("IIT-ARCHI", "Architecture (ISA — Groupe NAU)", "ARCHITECTURE", 6, ["architecture", "civil"], ALL_BACS, "pratique", 776,
     "architecture-2",
     "Cursus d'architecture en six années : projet architectural, conception, construction et urbanisme.",
     "Baccalauréat.",
     "Architecte, urbaniste, designer d'espaces."),
]

# ISB catalogue: DEMONSTRATION data, to be replaced by the ISB academic responsible (no official source in the repo).
ISB_PROGRAMS = [
    ("ISB-BBA", "Bachelor in Business Administration", "ISB", 3, ["business"], ALL_BACS + ["BAC_LETTRES"], "pratique", 6800,
     "Management, finance, marketing digital et entrepreneuriat (données de démonstration à valider par l'ISB).",
     "Baccalauréat toutes sections.", "Chargé de marketing, gestionnaire, entrepreneur, analyste financier junior."),
    ("ISB-DIGIMARK", "Licence Marketing Digital & E-commerce", "ISB", 3, ["business", "informatique"], ALL_BACS, "pratique", 6500,
     "Stratégie digitale, e-commerce, réseaux sociaux et analyse de données marketing (données de démonstration à valider par l'ISB).",
     "Baccalauréat toutes sections.", "Community manager, chef de projet e-commerce, growth marketer."),
    ("ISB-MBA", "Master in Business Administration", "ISB_MASTER", 2, ["business", "industriel"], ["LICENCE", "MASTER"], "equilibre", 8500,
     "Master en management stratégique et leadership (données de démonstration à valider par l'ISB).",
     "Licence ou équivalent.", "Manager, consultant, chef d'entreprise."),
]

ACCOUNTS = [
    ("admin@smartcampus.tn", "Administrateur Plateforme", "ADMIN", None, "Admin123!"),
    ("responsable.iit@smartcampus.tn", "Responsable Académique IIT", "RESPONSIBLE", "IIT", "Admin123!"),
    ("responsable.isb@smartcampus.tn", "Responsable Académique ISB", "RESPONSIBLE", "ISB", "Admin123!"),
    ("entretien@smartcampus.tn", "Responsable Entretiens", "INTERVIEWER", None, "Admin123!"),
    ("direction@smartcampus.tn", "Direction", "DIRECTION", None, "Admin123!"),
    ("candidat.demo@smartcampus.tn", "Candidat Démo", "CANDIDATE", None, "Demo123!"),
]


def ensure_schema(reset: bool = False) -> None:
    with engine.begin() as conn:
        if engine.dialect.name == "postgresql":
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    insp = inspect(engine)
    outdated = insp.has_table("programs") and (
        "tags_json" not in {c["name"] for c in insp.get_columns("programs")}
        or not insp.has_table("agent_traces")
        or "content_hash" not in {c["name"] for c in insp.get_columns("documents")}
    )
    if reset or outdated:
        print("Schema reset (" + ("--reset" if reset else "prototype schema detected") + ")...")
        Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def seed_database(db: Session) -> None:
    """Populate the catalogue, accounts and slots if empty (idempotent)."""
    if db.scalar(select(Institution.id).limit(1)) is None:
        iit = Institution(code="IIT", name="Institut International de Technologie (Sfax)")
        isb = Institution(code="ISB", name="International School of Business (Sfax)")
        db.add_all([iit, isb])
        db.flush()
        year_from, year_to = date(2026, 6, 1), date(2027, 5, 31)
        for code, title, cycle, years, tags, entry, ped, monthly, slug, desc, req, careers in IIT_PROGRAMS:
            p = Program(institution_id=iit.id, code=code, title=title, cycle=cycle, duration_years=years, description=desc,
                        admission_requirements=req, career_outcomes=careers, tags_json=tags, entry_levels_json=entry,
                        pedagogy=ped, source_url=f"{IIT_URL}/{slug}")
            db.add(p)
            db.flush()
            db.add(TuitionFee(program_id=p.id, academic_year="2026-2027", amount_tnd=monthly * 9,
                              payment_terms=IIT_TERMS.format(m=monthly), valid_from=year_from, valid_to=year_to))
        for code, title, cycle, years, tags, entry, ped, annual, desc, req, careers in ISB_PROGRAMS:
            p = Program(institution_id=isb.id, code=code, title=title, cycle=cycle, duration_years=years, description=desc,
                        admission_requirements=req, career_outcomes=careers, tags_json=tags, entry_levels_json=entry, pedagogy=ped)
            db.add(p)
            db.flush()
            db.add(TuitionFee(program_id=p.id, academic_year="2026-2027", amount_tnd=annual,
                              payment_terms="Tarif de démonstration — à valider par le responsable ISB",
                              valid_from=year_from, valid_to=year_to))

    for email, name, role, inst, pwd in ACCOUNTS:
        if not db.scalar(select(User).where(User.email == email)):
            db.add(User(email=email, full_name=name, role=role, institution_code=inst, password_hash=hash_password(pwd)))
    db.flush()

    if db.scalar(select(AppointmentSlot.id).limit(1)) is None:
        interviewer = db.scalar(select(User).where(User.role == "INTERVIEWER"))
        day = datetime.now(UTC).replace(hour=9, minute=0, second=0, microsecond=0) + timedelta(days=1)
        created = 0
        while created < 20:
            if day.weekday() < 5:
                for hour in (9, 11, 14, 15):  # 10:00, 12:00, 15:00, 16:00 Tunis time
                    start = day.replace(hour=hour)
                    db.add(AppointmentSlot(advisor_id=interviewer.id, starts_at=start, ends_at=start + timedelta(minutes=45)))
                    created += 1
            day += timedelta(days=1)
    db.commit()


def main() -> None:
    ensure_schema(reset="--reset" in sys.argv)
    with SessionLocal() as session:
        seed_database(session)
        stats = ingest_all(session)
    print(f"Seed completed. RAG index: {stats}")


if __name__ == "__main__":
    main()
