from sqlalchemy import (
    Boolean, CheckConstraint, Float, ForeignKey, String, Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class AllergenGroup(Base):
    """Top-level trigger category (milk, egg, soy, ...). BR-1."""
    __tablename__ = "allergen_groups"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)
    description: Mapped[str | None] = mapped_column(Text)

    ingredients: Mapped[list["CanonicalIngredient"]] = relationship(back_populates="allergen_group")


class CanonicalIngredient(Base):
    """Normalized unit of exposure. Belongs to at most one group (BR-2)."""
    __tablename__ = "canonical_ingredients"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    allergen_group_id: Mapped[int | None] = mapped_column(ForeignKey("allergen_groups.id"))
    # Highly refined derivatives, e.g. soy lecithin (BR-6).
    is_derivative: Mapped[bool] = mapped_column(Boolean, default=False)

    allergen_group: Mapped[AllergenGroup | None] = relationship(back_populates="ingredients")
    aliases: Mapped[list["IngredientAlias"]] = relationship(
        back_populates="canonical", cascade="all, delete-orphan"
    )


class IngredientAlias(Base):
    """A cleaned raw string known to mean a canonical ingredient."""
    __tablename__ = "ingredient_aliases"
    __table_args__ = (
        CheckConstraint("source IN ('seed','fuzzy','llm','user')", name="ck_alias_source"),
        CheckConstraint("confidence >= 0 AND confidence <= 1", name="ck_alias_confidence"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    alias: Mapped[str] = mapped_column(String(150), unique=True)  # stored in cleaned form
    canonical_id: Mapped[int] = mapped_column(ForeignKey("canonical_ingredients.id"))
    source: Mapped[str] = mapped_column(String(10), default="seed")
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    confirmed: Mapped[bool] = mapped_column(Boolean, default=True)  # BR-9

    canonical: Mapped[CanonicalIngredient] = relationship(back_populates="aliases")
