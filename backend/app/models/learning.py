from datetime import datetime
from typing import Any, Optional

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.curriculum import Exercise
from app.models.user import User, _in

EXECUTION_STATUSES = ("pending", "passed", "failed", "error", "timeout")


class Submission(Base):
    __tablename__ = "submissions"
    __table_args__ = (
        CheckConstraint(_in("execution_status", EXECUTION_STATUSES), name="execution_status"),
        Index("ix_submissions_user_id_exercise_id", "user_id", "exercise_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    exercise_id: Mapped[int] = mapped_column(ForeignKey("exercises.id"))
    submitted_code: Mapped[str] = mapped_column(Text)
    execution_status: Mapped[str] = mapped_column(
        String(20), default="pending", server_default="pending"
    )
    test_results: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    detected_errors: Mapped[Optional[list[dict[str, Any]]]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    user: Mapped[User] = relationship(back_populates="submissions")
    exercise: Mapped[Exercise] = relationship()


class LearnerProgress(Base):
    """Per-concept progress. mastery_score is a rule-based estimate, not a validated measure."""

    __tablename__ = "learner_progress"
    __table_args__ = (
        UniqueConstraint("user_id", "concept_id"),
        CheckConstraint("mastery_score BETWEEN 0 AND 1", name="mastery_range"),
        CheckConstraint("successful_attempts <= total_attempts", name="attempts_consistent"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    concept_id: Mapped[int] = mapped_column(ForeignKey("concepts.id"), index=True)
    mastery_score: Mapped[float] = mapped_column(default=0.0, server_default="0")
    total_attempts: Mapped[int] = mapped_column(default=0, server_default="0")
    successful_attempts: Mapped[int] = mapped_column(default=0, server_default="0")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    user: Mapped[User] = relationship(back_populates="progress")
