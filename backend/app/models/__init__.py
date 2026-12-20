"""Import every model so Base.metadata is complete (needed by Alembic and tests)."""

from app.models.curriculum import Concept, Exercise, LearningModule
from app.models.learning import LearnerProgress, Submission
from app.models.tutoring import TutoringMessage, TutoringSession
from app.models.user import User, UserPreference

__all__ = [
    "Concept",
    "Exercise",
    "LearnerProgress",
    "LearningModule",
    "Submission",
    "TutoringMessage",
    "TutoringSession",
    "User",
    "UserPreference",
]
