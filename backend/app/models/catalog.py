from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Institution(Base):
    __tablename__ = "institutions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    programs: Mapped[list["Program"]] = relationship(back_populates="institution", cascade="all, delete-orphan")


class Program(Base):
    __tablename__ = "programs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    institution_id: Mapped[int] = mapped_column(ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False)
    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    cycle: Mapped[str] = mapped_column(String(40), nullable=False)
    duration_years: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    admission_requirements: Mapped[str] = mapped_column(Text, default="", nullable=False)
    career_outcomes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    # Orientation metadata: domains/skills tags (e.g. ["informatique", "ia"]) and accepted entry levels
    # (e.g. ["BAC_MATH", "BAC_INFO", "LICENCE"]) used by the orientation scorer.
    tags_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    entry_levels_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    pedagogy: Mapped[str] = mapped_column(String(40), default="equilibre", nullable=False)
    source_url: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    is_published: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    institution: Mapped["Institution"] = relationship(back_populates="programs")
    specialties: Mapped[list["Specialty"]] = relationship(back_populates="program", cascade="all, delete-orphan")
    courses: Mapped[list["Course"]] = relationship(back_populates="program", cascade="all, delete-orphan")
    tuition_fees: Mapped[list["TuitionFee"]] = relationship(back_populates="program", cascade="all, delete-orphan")


class Specialty(Base):
    __tablename__ = "specialties"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id", ondelete="CASCADE"), nullable=False)
    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)

    program: Mapped["Program"] = relationship(back_populates="specialties")


class Course(Base):
    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id", ondelete="CASCADE"), nullable=False)
    specialty_id: Mapped[int | None] = mapped_column(ForeignKey("specialties.id", ondelete="SET NULL"), nullable=True)
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    credits: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    hours_volume: Mapped[int] = mapped_column(Integer, default=42, nullable=False)
    semester: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    syllabus: Mapped[str] = mapped_column(Text, default="", nullable=False)

    program: Mapped["Program"] = relationship(back_populates="courses")


class TuitionFee(Base):
    __tablename__ = "tuition_fees"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id", ondelete="CASCADE"), nullable=False)
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False)
    amount_tnd: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    payment_terms: Mapped[str] = mapped_column(Text, default="", nullable=False)
    valid_from: Mapped[date] = mapped_column(Date, nullable=False)
    valid_to: Mapped[date] = mapped_column(Date, nullable=False)
    is_published: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    program: Mapped["Program"] = relationship(back_populates="tuition_fees")
