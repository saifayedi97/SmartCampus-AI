from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import get_db
from app.main import app
from app.models.catalog import Course, Institution, Program, Specialty, TuitionFee

TEST_ENGINE = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(bind=TEST_ENGINE, autoflush=False, autocommit=False)

CATALOG_TABLES = [
    Institution.__table__,
    Program.__table__,
    Specialty.__table__,
    Course.__table__,
    TuitionFee.__table__,
]
for tbl in CATALOG_TABLES:
    tbl.create(bind=TEST_ENGINE, checkfirst=True)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


def test_health() -> None:
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_program_and_tuition_lifecycle() -> None:
    with TestingSessionLocal() as db:
        inst = Institution(code="IIT", name="Institut International de Technologie")
        db.add(inst)
        db.commit()
        db.refresh(inst)
        inst_id = inst.id

    # Create program
    res = client.post(
        "/api/v1/catalog/programs",
        json={
            "institution_id": inst_id,
            "code": "IIT-TEST-1",
            "title": "Licence Informatique",
            "cycle": "LICENCE",
            "duration_years": 3,
            "description": "Parcours pratique",
            "admission_requirements": "Bac",
            "is_published": True,
        },
    )
    assert res.status_code == 201
    program_id = res.json()["id"]

    # Search & filter
    res = client.get("/api/v1/catalog/programs", params={"cycle": "LICENCE", "q": "Informatique"})
    assert res.status_code == 200
    assert len(res.json()) == 1

    # Duplicate code returns 409
    dup = client.post(
        "/api/v1/catalog/programs",
        json={
            "institution_id": inst_id,
            "code": "IIT-TEST-1",
            "title": "Dup",
            "cycle": "LICENCE",
            "duration_years": 3,
        },
    )
    assert dup.status_code == 409

    # Create official tuition and expired/draft tuition
    res_t1 = client.post(
        "/api/v1/catalog/tuitions",
        json={
            "program_id": program_id,
            "academic_year": "2026-2027",
            "amount_tnd": 6500,
            "payment_terms": "3 tranches",
            "valid_from": "2026-06-01",
            "valid_to": "2027-05-31",
            "is_published": True,
        },
    )
    assert res_t1.status_code == 201

    res_t2 = client.post(
        "/api/v1/catalog/tuitions",
        json={
            "program_id": program_id,
            "academic_year": "2025-2026",
            "amount_tnd": 5900,
            "valid_from": "2025-06-01",
            "valid_to": "2026-05-31",
            "is_published": True,
        },
    )
    assert res_t2.status_code == 201

    # Official query on 2026-12-03 returns only valid 2026-2027 tuition
    official = client.get(
        "/api/v1/catalog/tuitions",
        params={"program_id": program_id, "official_only": True, "on_date": date(2026, 12, 3).isoformat()},
    )
    assert official.status_code == 200
    assert len(official.json()) == 1
    assert official.json()[0]["academic_year"] == "2026-2027"
