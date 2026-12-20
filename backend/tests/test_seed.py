import copy

import pytest
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Concept, Exercise, LearningModule
from app.seed.curriculum_data import CURRICULUM
from app.seed.loader import seed_curriculum
from app.seed.validation import validate_curriculum


def count(db: Session, model) -> int:
    return db.scalar(select(func.count()).select_from(model))


def test_shipped_curriculum_is_valid() -> None:
    data = validate_curriculum(CURRICULUM)
    assert 15 <= len(data.exercises) <= 20
    assert len(data.modules) == 9


def test_seed_inserts_expected_rows(db: Session) -> None:
    created = seed_curriculum(db)
    assert created == {"modules": 9, "concepts": len(CURRICULUM["concepts"]), "exercises": len(CURRICULUM["exercises"])}
    ex = db.scalars(select(Exercise).where(Exercise.slug == "sum_to_n")).one()
    assert ex.concept.name == "loop_accumulation"
    assert any(t["hidden"] for t in ex.test_cases) and ex.reference_solution


def test_seed_is_idempotent(db: Session) -> None:
    seed_curriculum(db)
    ids = sorted(db.scalars(select(Exercise.id)))
    assert seed_curriculum(db) == {"modules": 0, "concepts": 0, "exercises": 0}
    assert sorted(db.scalars(select(Exercise.id))) == ids
    assert count(db, LearningModule) == 9


def test_reseed_updates_existing_rows(db: Session) -> None:
    seed_curriculum(db)
    changed = copy.deepcopy(CURRICULUM)
    changed["exercises"][0]["title"] = "Renamed"
    seed_curriculum(db, changed)
    assert count(db, Exercise) == len(CURRICULUM["exercises"])
    assert db.scalars(select(Exercise).where(Exercise.position == 1, Exercise.module_id == 1)).one().title == "Renamed"


def test_prerequisites_are_resolved_to_ids(db: Session) -> None:
    seed_curriculum(db)
    loops = db.scalars(select(Concept).where(Concept.name == "loop_accumulation")).one()
    assert [db.get(Concept, i).name for i in loops.prerequisites] == ["for_loops"]


def _mutate(fn):
    data = copy.deepcopy(CURRICULUM)
    fn(data)
    return data


@pytest.mark.parametrize(
    "mutation",
    [
        lambda d: [t.update(hidden=False) for t in d["exercises"][0]["test_cases"]],  # no hidden case
        lambda d: [t.update(hidden=True) for t in d["exercises"][0]["test_cases"]],  # no visible case
        lambda d: d["exercises"][0].update(module=99),
        lambda d: d["exercises"][0].update(difficulty=9),
        lambda d: d["exercises"][0].update(reference_solution="def broken(:"),
        lambda d: d["exercises"][1].update(slug=d["exercises"][0]["slug"]),
        lambda d: d["exercises"][0].update(test_cases=d["exercises"][0]["test_cases"][:2]),
        lambda d: d["exercises"][-1]["test_cases"][0].update(function="not_defined"),
        lambda d: d["concepts"][0].update(prerequisites=["ghost"]),
    ],
)
def test_invalid_data_is_rejected_before_any_write(db: Session, mutation) -> None:
    with pytest.raises(ValidationError):
        seed_curriculum(db, _mutate(mutation))
    assert count(db, LearningModule) == 0
