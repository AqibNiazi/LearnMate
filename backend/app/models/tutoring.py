from datetime import datetime
from typing import Optional

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.user import User, _in

SESSION_STATUSES = ("active", "closed")
MESSAGE_ROLES = ("student", "tutor", "system")
RESPONSE_TYPES = ("hint", "explanation", "example", "steps", "solution", "check")


class TutoringSession(Base):
    __tablename__ = "tutoring_sessions"
    __table_args__ = (
        CheckConstraint(_in("session_status", SESSION_STATUSES), name="session_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    exercise_id: Mapped[int] = mapped_column(ForeignKey("exercises.id"), index=True)
    session_status: Mapped[str] = mapped_column(
        String(20), default="active", server_default="active"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    user: Mapped[User] = relationship(back_populates="tutoring_sessions")
    messages: Mapped[list["TutoringMessage"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", order_by="TutoringMessage.id"
    )


class TutoringMessage(Base):
    __tablename__ = "tutoring_messages"
    __table_args__ = (
        CheckConstraint(_in("message_role", MESSAGE_ROLES), name="message_role"),
        CheckConstraint(
            f"response_type IS NULL OR {_in('response_type', RESPONSE_TYPES)}",
            name="response_type",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("tutoring_sessions.id", ondelete="CASCADE"), index=True
    )
    message_role: Mapped[str] = mapped_column(String(20))
    message_content: Mapped[str] = mapped_column(Text)
    response_type: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    session: Mapped[TutoringSession] = relationship(back_populates="messages")
