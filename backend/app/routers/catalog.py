from datetime import date

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import require_roles
from app.models.catalog import Institution, Program, TuitionFee
from app.schemas.catalog import ProgramCreate, ProgramOut, ProgramUpdate, TuitionCreate, TuitionOut

router = APIRouter(prefix="/catalog", tags=["Catalog"])
catalog_editor = require_roles("RESPONSIBLE")


@router.get("/programs", response_model=list[ProgramOut])
def list_programs(
    cycle: str | None = Query(default=None),
    q: str | None = Query(default=None),
    published_only: bool = Query(default=True),
    db: Session = Depends(get_db),
) -> list[Program]:
    """List programs with optional cycle, search query, and publication filter."""
    stmt = select(Program)
    if published_only:
        stmt = stmt.where(Program.is_published.is_(True))
    if cycle:
        stmt = stmt.where(Program.cycle == cycle)
    if q:
        pattern = f"%{q}%"
        stmt = stmt.where(Program.title.ilike(pattern) | Program.description.ilike(pattern))
    return list(db.scalars(stmt.order_by(Program.id)).all())


@router.get("/programs/{program_id}", response_model=ProgramOut)
def get_program(program_id: int, db: Session = Depends(get_db)) -> Program:
    program = db.get(Program, program_id)
    if not program:
        raise AppError(status.HTTP_404_NOT_FOUND, "PROGRAM_NOT_FOUND", "Formation introuvable.")
    return program


@router.post("/programs", response_model=ProgramOut, status_code=status.HTTP_201_CREATED)
def create_program(payload: ProgramCreate, db: Session = Depends(get_db), _editor=Depends(catalog_editor)) -> Program:
    if not db.get(Institution, payload.institution_id):
        raise AppError(status.HTTP_404_NOT_FOUND, "INSTITUTION_NOT_FOUND", "Établissement introuvable.")
    if db.scalar(select(Program).where(Program.code == payload.code)):
        raise AppError(status.HTTP_409_CONFLICT, "PROGRAM_CODE_EXISTS", "Ce code formation existe déjà.")
    program = Program(**payload.model_dump())
    db.add(program)
    db.commit()
    db.refresh(program)
    return program


@router.patch("/programs/{program_id}", response_model=ProgramOut)
def update_program(program_id: int, payload: ProgramUpdate, db: Session = Depends(get_db), _editor=Depends(catalog_editor)) -> Program:
    program = db.get(Program, program_id)
    if not program:
        raise AppError(status.HTTP_404_NOT_FOUND, "PROGRAM_NOT_FOUND", "Formation introuvable.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(program, field, value)
    db.commit()
    db.refresh(program)
    return program


@router.delete("/programs/{program_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_program(program_id: int, db: Session = Depends(get_db), _editor=Depends(catalog_editor)) -> None:
    program = db.get(Program, program_id)
    if not program:
        raise AppError(status.HTTP_404_NOT_FOUND, "PROGRAM_NOT_FOUND", "Formation introuvable.")
    db.delete(program)
    db.commit()


@router.get("/tuitions", response_model=list[TuitionOut])
def list_tuitions(
    program_id: int | None = Query(default=None),
    official_only: bool = Query(default=True),
    on_date: date | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[TuitionFee]:
    """List tuition fees, filtering by published and validity period when official_only=True."""
    stmt = select(TuitionFee)
    if program_id is not None:
        stmt = stmt.where(TuitionFee.program_id == program_id)
    if official_only:
        check_date = on_date or date.today()
        stmt = stmt.where(
            TuitionFee.is_published.is_(True),
            TuitionFee.valid_from <= check_date,
            TuitionFee.valid_to >= check_date,
        )
    return list(db.scalars(stmt.order_by(TuitionFee.id)).all())


@router.post("/tuitions", response_model=TuitionOut, status_code=status.HTTP_201_CREATED)
def create_tuition(payload: TuitionCreate, db: Session = Depends(get_db), _editor=Depends(catalog_editor)) -> TuitionFee:
    if not db.get(Program, payload.program_id):
        raise AppError(status.HTTP_404_NOT_FOUND, "PROGRAM_NOT_FOUND", "Formation introuvable.")
    if payload.valid_to < payload.valid_from:
        raise AppError(status.HTTP_400_BAD_REQUEST, "INVALID_VALIDITY_DATES", "valid_to doit être >= valid_from.")
    tuition = TuitionFee(**payload.model_dump())
    db.add(tuition)
    db.commit()
    db.refresh(tuition)
    return tuition
