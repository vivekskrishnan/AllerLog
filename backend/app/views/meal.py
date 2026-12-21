"""View layer for meals: request/response shapes and the presenter."""
from datetime import datetime, timezone

from pydantic import BaseModel, Field

from app.models.meal import Meal, MealIngredient


class MealCreate(BaseModel):
    dish_name: str = Field(min_length=1, max_length=100)
    ingredients: str = Field(min_length=1, max_length=2000, description="Comma-separated")
    eaten_at: datetime | None = Field(default=None, description="Defaults to now; ISO 8601")


class MealIngredientOut(BaseModel):
    id: int
    raw: str
    canonical: str | None
    allergen_group: str | None
    is_derivative: bool
    status: str  # resolved | suggested | unresolved
    confidence: float
    is_new_proposal: bool  # AI proposes creating this ingredient; awaiting confirmation


class MealOut(BaseModel):
    id: int
    name: str
    eaten_at: datetime  # always UTC, serialized with a Z suffix
    ingredients: list[MealIngredientOut]
    allergen_groups: list[str]  # resolved items only (BR-9)
    unresolved_count: int  # BR-8


def present_ingredient(mi: MealIngredient) -> MealIngredientOut:
    c = mi.canonical
    return MealIngredientOut(
        id=mi.id,
        raw=mi.raw_text,
        canonical=c.name if c else mi.proposed_name,
        allergen_group=(
            c.allergen_group.name if c and c.allergen_group else (None if c else mi.proposed_group)
        ),
        is_derivative=bool(c and c.is_derivative),
        status=mi.status,
        confidence=mi.confidence,
        is_new_proposal=bool(mi.proposed_name and c is None),
    )


def present_meal(meal: Meal) -> MealOut:
    items = [present_ingredient(mi) for mi in meal.ingredients]
    return MealOut(
        id=meal.id,
        name=meal.name,
        eaten_at=meal.eaten_at.replace(tzinfo=timezone.utc),
        ingredients=items,
        allergen_groups=sorted(
            {i.allergen_group for i in items if i.status == "resolved" and i.allergen_group}
        ),
        unresolved_count=sum(1 for i in items if i.status == "unresolved"),
    )
