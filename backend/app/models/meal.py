from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.models.ingredient import CanonicalIngredient
from app.models.timing import utcnow


class Meal(Base):
    """A dish eaten at a point in time (BR-11)."""
    __tablename__ = "meals"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    eaten_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    ingredients: Mapped[list["MealIngredient"]] = relationship(
        back_populates="meal", cascade="all, delete-orphan", order_by="MealIngredient.id"
    )


class MealIngredient(Base):
    """One ingredient of a meal. raw_text is kept so it can be re-resolved later (BR-10)."""
    __tablename__ = "meal_ingredients"
    __table_args__ = (
        CheckConstraint("status IN ('resolved','suggested','unresolved')", name="ck_mi_status"),
        CheckConstraint("confidence >= 0 AND confidence <= 1", name="ck_mi_confidence"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    meal_id: Mapped[int] = mapped_column(ForeignKey("meals.id", ondelete="CASCADE"), index=True)
    raw_text: Mapped[str] = mapped_column(String(150))
    # For status 'suggested' this is the suggestion, which is not yet trusted (BR-9).
    canonical_id: Mapped[int | None] = mapped_column(ForeignKey("canonical_ingredients.id"))
    status: Mapped[str] = mapped_column(String(10))
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    # LLM proposal for an ingredient that does not exist yet (status 'suggested', no canonical_id).
    # Becomes a real ingredient (and group, if new) only when the user confirms (BR-9).
    proposed_name: Mapped[str | None] = mapped_column(String(100))
    proposed_group: Mapped[str | None] = mapped_column(String(50))
    proposed_is_derivative: Mapped[bool] = mapped_column(Boolean, default=False)

    meal: Mapped[Meal] = relationship(back_populates="ingredients")
    canonical: Mapped[CanonicalIngredient | None] = relationship()
