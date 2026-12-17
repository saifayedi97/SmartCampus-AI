from datetime import date
from pydantic import BaseModel, ConfigDict, Field


class ProgramCreate(BaseModel):
    institution_id: int
    code: str = Field(min_length=2, max_length=40)
    title: str = Field(min_length=2, max_length=200)
    cycle: str = Field(min_length=2, max_length=40)
    duration_years: int = Field(ge=1, le=6)
    description: str = ""
    admission_requirements: str = ""
    career_outcomes: str = ""
    tags_json: list[str] = []
    entry_levels_json: list[str] = []
    pedagogy: str = "equilibre"
    source_url: str = ""
    is_published: bool = True


class ProgramUpdate(BaseModel):
    title: str | None = None
    cycle: str | None = None
    duration_years: int | None = Field(default=None, ge=1, le=6)
    description: str | None = None
    admission_requirements: str | None = None
    career_outcomes: str | None = None
    tags_json: list[str] | None = None
    entry_levels_json: list[str] | None = None
    pedagogy: str | None = None
    is_published: bool | None = None


class ProgramOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    institution_id: int
    code: str
    title: str
    cycle: str
    duration_years: int
    description: str
    admission_requirements: str
    career_outcomes: str = ""
    tags_json: list[str] = []
    entry_levels_json: list[str] = []
    pedagogy: str = "equilibre"
    source_url: str = ""
    is_published: bool


class TuitionCreate(BaseModel):
    program_id: int
    academic_year: str = Field(min_length=4, max_length=20)
    amount_tnd: float = Field(gt=0)
    payment_terms: str = ""
    valid_from: date
    valid_to: date
    is_published: bool = True


class TuitionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    program_id: int
    academic_year: str
    amount_tnd: float
    payment_terms: str
    valid_from: date
    valid_to: date
    is_published: bool
