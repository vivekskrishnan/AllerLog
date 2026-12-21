"""View layer for the review queue and ingredient catalog."""
from datetime import datetime, timezone

from pydantic import BaseModel, Field

from app.models.ingredient import AllergenGroup, CanonicalIngredient
from app.models.meal import MealIngredient
from app.models.review import ConfirmOutcome


class IngredientOut(BaseModel):
    id: int
    name: str
    allergen_group: str | None
    is_derivative: bool


class AllergenGroupOut(BaseModel):
    id: int
    name: str


class ProposalOut(BaseModel):
    """A new ingredient the AI suggests creating; nothing exists until the user confirms."""
    name: str
    allergen_group: str | None
    is_derivative: bool


class ReviewItemOut(BaseModel):
    id: int  # meal_ingredient id
    raw: str
    status: str  # suggested | unresolved
    confidence: float
    suggestion: IngredientOut | None  # existing ingredient, for suggested items
    proposal: ProposalOut | None  # new ingredient, for suggested items
    meal_id: int
    meal_name: str
    eaten_at: datetime


class NewIngredientIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    allergen_group_id: int | None = None
    allergen_group_name: str | None = Field(default=None, max_length=50)  # find-or-create
    is_derivative: bool = False


class ConfirmRequest(BaseModel):
    """Empty body accepts the current suggestion. Otherwise give one of the two fields."""
    canonical_id: int | None = None
    new_ingredient: NewIngredientIn | None = None


class ConfirmOut(BaseModel):
    alias: str
    canonical: str
    also_fixed: int


def present_ingredient(c: CanonicalIngredient) -> IngredientOut:
    return IngredientOut(
        id=c.id,
        name=c.name,
        allergen_group=c.allergen_group.name if c.allergen_group else None,
        is_derivative=c.is_derivative,
    )


def present_group(g: AllergenGroup) -> AllergenGroupOut:
    return AllergenGroupOut(id=g.id, name=g.name)


def present_review_item(mi: MealIngredient) -> ReviewItemOut:
    return ReviewItemOut(
        id=mi.id,
        raw=mi.raw_text,
        status=mi.status,
        confidence=mi.confidence,
        suggestion=present_ingredient(mi.canonical) if mi.canonical else None,
        proposal=(
            ProposalOut(
                name=mi.proposed_name,
                allergen_group=mi.proposed_group,
                is_derivative=bool(mi.proposed_is_derivative),
            )
            if mi.proposed_name else None
        ),
        meal_id=mi.meal_id,
        meal_name=mi.meal.name,
        eaten_at=mi.meal.eaten_at.replace(tzinfo=timezone.utc),
    )


def present_confirm(o: ConfirmOutcome) -> ConfirmOut:
    return ConfirmOut(alias=o.alias, canonical=o.canonical, also_fixed=o.also_fixed)
