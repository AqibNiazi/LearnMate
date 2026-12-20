"""Idempotent curriculum seeding. Keys: module.sequence_number, concept.name, exercise.slug."""
from typing import Any, TypeVar

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Concept, Exercise, LearningModule
from app.seed.curriculum_data import CURRICULUM
from app.seed.validation import validate_curriculum

T = TypeVar("T")


def _upsert(db: Session, model: type[T], lookup: dict[str, Any], values: dict[str, Any]) -> tuple[T, bool]:
    obj = db.scalar(select(model).filter_by(**lookup))
    created = obj is None
    if obj is None:
        obj = model(**lookup)
        db.add(obj)
    for key, value in values.items():
        setattr(obj, key, value)
    db.flush()
    return obj, created


def seed_curriculum(db: Session, raw: dict[str, Any] | None = None) -> dict[str, int]:
    """Validate then upsert the curriculum in one transaction. Returns number of rows created."""
    data = validate_curriculum(raw if raw is not None else CURRICULUM)  # raises before any write
    created = {"modules": 0, "concepts": 0, "exercises": 0}

    modules: dict[int, LearningModule] = {}
    for m in data.modules:
        obj, new = _upsert(
            db, LearningModule, {"sequence_number": m.sequence_number},
            {"title": m.title, "description": m.description, "difficulty": m.difficulty},
        )
        modules[m.sequence_number] = obj
        created["modules"] += new

    concepts: dict[str, Concept] = {}
    for c in data.concepts:
        obj, new = _upsert(
            db, Concept, {"name": c.name},
            {"module_id": modules[c.module].id, "description": c.description},
        )
        concepts[c.name] = obj
        created["concepts"] += new
    for c in data.concepts:  # second pass: prerequisites need every concept id
        concepts[c.name].prerequisites = [concepts[p].id for p in c.prerequisites]

    for e in data.exercises:
        _, new = _upsert(
            db, Exercise, {"slug": e.slug},
            {
                "module_id": modules[e.module].id,
                "concept_id": concepts[e.concept].id,
                "position": e.position,
                "title": e.title,
                "difficulty": e.difficulty,
                "description": e.description,
                "learning_objectives": e.learning_objectives,
                "starter_code": e.starter_code,
                "examples": [x.model_dump() for x in e.examples],
                "hints": e.hints,
                "expected_behavior": e.expected_behavior,
                "reference_solution": e.reference_solution,
                "test_cases": [t.model_dump() for t in e.test_cases],
                "common_misconceptions": e.common_misconceptions,
            },
        )
        created["exercises"] += new

    db.commit()
    return created
