from datetime import date
import hashlib

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.database import Base, SessionLocal, engine
from app.models import Course, Institution, Program, Specialty, TuitionFee, User


def _hash_password(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def seed_database(db: Session) -> None:
    """Populate initial IIT/ISB catalog and demo accounts if empty."""
    if db.scalar(select(Institution.id).limit(1)) is not None:
        return

    iit = Institution(code="IIT", name="Institut International de Technologie")
    isb = Institution(code="ISB", name="International School of Business")
    db.add_all([iit, isb])
    db.flush()

    licence_info = Program(
        institution_id=iit.id,
        code="IIT-LIC-INFO",
        title="Licence en Génie Logiciel et Systèmes d'Information",
        cycle="LICENCE",
        duration_years=3,
        description="Formation pratique orientée développement logiciel, bases de données et systèmes.",
        admission_requirements="Baccalauréat Scientifique, Technique ou Économie/Gestion.",
        is_published=True,
    )
    prepa_iit = Program(
        institution_id=iit.id,
        code="IIT-PREPA",
        title="Cycle Préparatoire Intégré",
        cycle="PREPA",
        duration_years=2,
        description="Préparation intensive en mathématiques, physique et informatique vers le cycle ingénieur.",
        admission_requirements="Baccalauréat Mathématiques, Sciences Expérimentales ou Technique.",
        is_published=True,
    )
    ing_info = Program(
        institution_id=iit.id,
        code="IIT-ING-INFO",
        title="Cycle Ingénieur en Génie Informatique",
        cycle="INGENIEUR",
        duration_years=3,
        description="Formation d'ingénieur en génie logiciel, IA générative, cloud et cybersécurité.",
        admission_requirements="Cycle Préparatoire, Licence en Informatique ou équivalence validée.",
        is_published=True,
    )
    isb_bba = Program(
        institution_id=isb.id,
        code="ISB-BBA",
        title="Bachelor in Business Administration",
        cycle="ISB",
        duration_years=3,
        description="Formation en management, finance, marketing digital et entrepreneuriat.",
        admission_requirements="Baccalauréat toutes sections.",
        is_published=True,
    )
    db.add_all([licence_info, prepa_iit, ing_info, isb_bba])
    db.flush()

    spec_gl = Specialty(
        program_id=ing_info.id,
        code="ING-GL",
        name="Génie Logiciel & IA",
        description="Architecture logicielle, systèmes distribués et IA générative.",
    )
    db.add(spec_gl)
    db.flush()

    db.add_all([
        Course(program_id=ing_info.id, specialty_id=spec_gl.id, code="IAG-301", title="IA Générative & Agents", credits=4, hours_volume=42, semester=5, syllabus="LLM, RAG, LangGraph, fine-tuning LoRA/QLoRA."),
        Course(program_id=licence_info.id, code="DEV-101", title="Algorithmique & Python", credits=5, hours_volume=56, semester=1, syllabus="Bases de la programmation structurée et orientée objet."),
        Course(program_id=prepa_iit.id, code="MAT-101", title="Analyse & Algèbre Linéaire", credits=6, hours_volume=70, semester=1, syllabus="Fondamentaux mathématiques pour l'ingénieur."),
    ])

    db.add_all([
        TuitionFee(program_id=licence_info.id, academic_year="2026-2027", amount_tnd=6500.00, payment_terms="3 tranches", valid_from=date(2026, 6, 1), valid_to=date(2027, 5, 31), is_published=True),
        TuitionFee(program_id=prepa_iit.id, academic_year="2026-2027", amount_tnd=7200.00, payment_terms="3 tranches", valid_from=date(2026, 6, 1), valid_to=date(2027, 5, 31), is_published=True),
        TuitionFee(program_id=ing_info.id, academic_year="2026-2027", amount_tnd=8500.00, payment_terms="3 tranches", valid_from=date(2026, 6, 1), valid_to=date(2027, 5, 31), is_published=True),
        TuitionFee(program_id=isb_bba.id, academic_year="2026-2027", amount_tnd=6800.00, payment_terms="3 tranches", valid_from=date(2026, 6, 1), valid_to=date(2027, 5, 31), is_published=True),
    ])

    db.add_all([
        User(email="responsable.iit@smartcampus.tn", password_hash=_hash_password("Admin123!"), full_name="Responsable IIT", role="RESPONSIBLE"),
        User(email="responsable.isb@smartcampus.tn", password_hash=_hash_password("Admin123!"), full_name="Responsable ISB", role="RESPONSIBLE"),
        User(email="candidat.demo@smartcampus.tn", password_hash=_hash_password("Demo123!"), full_name="Candidat Démo", role="CANDIDATE"),
    ])
    db.commit()


if __name__ == "__main__":
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as session:
        seed_database(session)
    print("Seed completed successfully.")
