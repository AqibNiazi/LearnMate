from typing import Any

from sqlalchemy import JSON, CheckConstraint, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class LearningModule(Base):
    __tablename__ = "learning_modules"
    __table_args__ = (
        CheckConstraint("difficulty BETWEEN 1 AND 5", name="difficulty_range"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    difficulty: Mapped[int] = mapped_column(default=1)
    sequence_number: Mapped[int] = mapped_column(unique=True)

    concepts: Mapped[list["Concept"]] = relationship(back_populates="module")
    exercises: Mapped[list["Exercise"]] = relationship(back_populates="module")


class Concept(Base):
    __tablename__ = "concepts"

    id: Mapped[int] = mapped_column(primary_key=True)
    module_id: Mapped[int] = mapped_column(ForeignKey("learning_modules.id"), index=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    description: Mapped[str] = mapped_column(Text, default="")
    # List of prerequisite concept ids (kept as JSON; promote to a join table if queried).
    prerequisites: Mapped[list[int]] = mapped_column(JSON, default=list)

    module: Mapped[LearningModule] = relationship(back_populates="concepts")
    exercises: Mapped[list["Exercise"]] = relationship(back_populates="concept")


class Exercise(Base):
    __tablename__ = "exercises"
    __table_args__ = (
    CheckConstraint("difficulty BETWEEN 1 AND 5", name="difficulty_range"),
 UniqueConstraint(
    "module_id",
    "position",
    name="uq_exercises_module_position",
)
)

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True)  # stable public identifier
    position: Mapped[int] = mapped_column(default=0)  # order within the module
    module_id: Mapped[int] = mapped_column(ForeignKey("learning_modules.id"), index=True)
    concept_id: Mapped[int] = mapped_column(ForeignKey("concepts.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    difficulty: Mapped[int] = mapped_column(default=1)
    starter_code: Mapped[str] = mapped_column(Text, default="")
    reference_solution: Mapped[str] = mapped_column(Text)
    test_cases: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    common_misconceptions: Mapped[list[str]] = mapped_column(JSON, default=list)
    learning_objectives: Mapped[list[str]] = mapped_column(JSON, default=list)
    examples: Mapped[list[dict[str, str]]] = mapped_column(JSON, default=list)  # public input/output samples
    expected_behavior: Mapped[str] = mapped_column(Text, default="")
    # Server-side only until the tutoring milestone serves them through the adaptive engine.
    hints: Mapped[list[str]] = mapped_column(JSON, default=list)

    module: Mapped[LearningModule] = relationship(back_populates="exercises")
    concept: Mapped[Concept] = relationship(back_populates="exercises")
