from datetime import datetime

from sqlalchemy import CheckConstraint, Column, DateTime, ForeignKey, String, Table
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.models.timing import utcnow

# Join table: which symptoms a reaction had. Rows are removed with their reaction.
reaction_symptoms = Table(
    "reaction_symptoms",
    Base.metadata,
    Column("reaction_id", ForeignKey("reactions.id", ondelete="CASCADE"), primary_key=True),
    Column("symptom_id", ForeignKey("symptoms.id"), primary_key=True),
)


class Symptom(Base):
    """A seeded symptom a reaction can include (hives, nausea, ...)."""
    __tablename__ = "symptoms"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)


class Reaction(Base):
    """An episode of symptoms. occurred_at is when symptoms began (BR-12)."""
    __tablename__ = "reactions"
    __table_args__ = (CheckConstraint("severity BETWEEN 1 AND 5", name="ck_reaction_severity"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    severity: Mapped[int]  # 1 (mild) to 5 (severe)
    notes: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    symptoms: Mapped[list[Symptom]] = relationship(secondary=reaction_symptoms, order_by="Symptom.name")
