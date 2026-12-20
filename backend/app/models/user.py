from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, String, func, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.learning import LearnerProgress, Submission
    from app.models.tutoring import TutoringSession

ASSISTANCE_MODES = ("hint_first", "on_request")
EXPLANATION_LEVELS = ("simple", "detailed")
INTERVENTION_FREQUENCIES = ("low", "normal", "high")


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    preferences: Mapped[Optional["UserPreference"]] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    submissions: Mapped[list["Submission"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    progress: Mapped[list["LearnerProgress"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    tutoring_sessions: Mapped[list["TutoringSession"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class UserPreference(Base):
    __tablename__ = "user_preferences"
    __table_args__ = (
        CheckConstraint(_in("assistance_mode", ASSISTANCE_MODES), name="assistance_mode"),
        CheckConstraint(_in("explanation_level", EXPLANATION_LEVELS), name="explanation_level"),
        CheckConstraint(
            _in("intervention_frequency", INTERVENTION_FREQUENCIES),
            name="intervention_frequency",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    assistance_mode: Mapped[str] = mapped_column(
        String(20), default="hint_first", server_default="hint_first"
    )
    explanation_level: Mapped[str] = mapped_column(
        String(20), default="simple", server_default="simple"
    )
    intervention_frequency: Mapped[str] = mapped_column(
        String(20), default="normal", server_default="normal"
    )
    personalization_enabled: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=true()
    )

    user: Mapped[User] = relationship(back_populates="preferences")
