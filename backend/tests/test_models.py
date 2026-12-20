import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    Concept,
    Exercise,
    LearnerProgress,
    LearningModule,
    Submission,
    TutoringMessage,
    TutoringSession,
    User,
    UserPreference,
)


def seed(db: Session) -> tuple[User, Exercise, Concept]:
    module = LearningModule(title="Loops", description="", difficulty=1, sequence_number=3)
    concept = Concept(module=module, name="loop_accumulation", prerequisites=[])
    exercise = Exercise(
        module=module,
        concept=concept,
        slug="sum_1_to_10",
        title="Sum 1..10",
        description="Sum numbers from 1 to 10.",
        reference_solution="print(sum(range(1, 11)))",
        test_cases=[{"input": "", "expected_output": "55"}],
    )
    user = User(name="Ada", email="ada@example.com", password_hash="x")
    db.add_all([module, concept, exercise, user])
    db.commit()
    return user, exercise, concept


def count(db: Session, model) -> int:
    return db.scalar(select(func.count()).select_from(model))


def test_preferences_defaults(db: Session) -> None:
    user, _, _ = seed(db)
    user.preferences = UserPreference()
    db.commit()
    prefs = db.scalars(select(UserPreference)).one()
    assert (prefs.assistance_mode, prefs.explanation_level) == ("hint_first", "simple")
    assert prefs.intervention_frequency == "normal"
    assert prefs.personalization_enabled is True


def test_curriculum_relationships_and_json(db: Session) -> None:
    _, exercise, concept = seed(db)
    assert exercise.concept is concept
    assert concept.module.exercises == [exercise]
    assert exercise.test_cases[0]["expected_output"] == "55"


def test_submission_defaults_and_json(db: Session) -> None:
    user, exercise, _ = seed(db)
    db.add(
        Submission(
            user=user,
            exercise=exercise,
            submitted_code="total = 0",
            detected_errors=[{"category": "accumulator_overwrite"}],
        )
    )
    db.commit()
    sub = db.scalars(select(Submission)).one()
    assert sub.execution_status == "pending"
    assert sub.detected_errors[0]["category"] == "accumulator_overwrite"
    assert sub.created_at is not None


def test_tutoring_messages_ordered(db: Session) -> None:
    user, exercise, _ = seed(db)
    session = TutoringSession(user=user, exercise_id=exercise.id)
    session.messages = [
        TutoringMessage(message_role="student", message_content="help"),
        TutoringMessage(message_role="tutor", message_content="hint", response_type="hint"),
    ]
    db.add(session)
    db.commit()
    assert [m.message_role for m in session.messages] == ["student", "tutor"]
    assert session.session_status == "active"


def test_duplicate_email_rejected(db: Session) -> None:
    seed(db)
    db.add(User(name="Other", email="ada@example.com", password_hash="y"))
    with pytest.raises(IntegrityError):
        db.commit()


def test_progress_unique_per_user_and_concept(db: Session) -> None:
    user, _, concept = seed(db)
    db.add(LearnerProgress(user_id=user.id, concept_id=concept.id))
    db.commit()
    db.add(LearnerProgress(user_id=user.id, concept_id=concept.id))
    with pytest.raises(IntegrityError):
        db.commit()


@pytest.mark.parametrize(
    "kwargs", [{"mastery_score": 1.5}, {"total_attempts": 1, "successful_attempts": 2}]
)
def test_progress_check_constraints(db: Session, kwargs) -> None:
    user, _, concept = seed(db)
    db.add(LearnerProgress(user_id=user.id, concept_id=concept.id, **kwargs))
    with pytest.raises(IntegrityError):
        db.commit()


def test_invalid_preference_value_rejected(db: Session) -> None:
    user, _, _ = seed(db)
    user.preferences = UserPreference(assistance_mode="always_solution")
    with pytest.raises(IntegrityError):
        db.commit()


def test_deleting_user_removes_learning_records(db: Session) -> None:
    user, exercise, concept = seed(db)
    user.preferences = UserPreference()
    db.add_all(
        [
            Submission(user=user, exercise=exercise, submitted_code="x"),
            LearnerProgress(user=user, concept_id=concept.id),
            TutoringSession(user=user, exercise_id=exercise.id),
        ]
    )
    db.commit()
    db.delete(user)
    db.commit()
    for model in (UserPreference, Submission, LearnerProgress, TutoringSession):
        assert count(db, model) == 0
    assert count(db, Exercise) == 1  # curriculum is untouched
