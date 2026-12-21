"""Business rules for logging meals (BR-8, BR-11, BR-13). Raises MealError on rule violations."""
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.errors import DomainError
from app.models.ingredient import CanonicalIngredient
from app.models.meal import Meal, MealIngredient
from app.models.normalizer import normalize
from app.models.text import split_ingredients
from app.models.timing import resolve_event_time

MAX_INGREDIENTS = 50
MAX_NAME_LEN = 100
MAX_RAW_LEN = 150


class MealError(DomainError):
    """A meal-logging rule was violated."""


def clean_dish_name(name: str) -> str:
    name = name.strip()
    if not name:
        raise MealError("Provide a dish name.")
    if len(name) > MAX_NAME_LEN:
        raise MealError(f"Dish name must be at most {MAX_NAME_LEN} characters.")
    return name


def parse_ingredient_list(text: str) -> list[str]:
    raws = split_ingredients(text)
    if not raws:
        raise MealError("Provide at least one ingredient.")
    if len(raws) > MAX_INGREDIENTS:
        raise MealError(f"At most {MAX_INGREDIENTS} ingredients per dish.")
    too_long = next((r for r in raws if len(r) > MAX_RAW_LEN), None)
    if too_long:
        raise MealError(f"Each ingredient must be at most {MAX_RAW_LEN} characters.")
    return raws


def create_meal(
    session: Session, dish_name: str, ingredients_text: str, eaten_at: datetime | None = None
) -> Meal:
    name = clean_dish_name(dish_name)
    raws = parse_ingredient_list(ingredients_text)

    eaten = resolve_event_time(eaten_at, "Meal", MealError)  # BR-13

    meal = Meal(name=name, eaten_at=eaten)
    for raw in raws:
        r = normalize(raw, session, use_llm=True)
        meal.ingredients.append(
            MealIngredient(
                raw_text=raw,
                canonical_id=r.canonical.id if r.canonical else None,
                status=r.status,
                confidence=r.confidence,
                proposed_name=r.proposal.name if r.proposal else None,
                proposed_group=r.proposal.group if r.proposal else None,
                proposed_is_derivative=bool(r.proposal and r.proposal.is_derivative),
            )
        )
    session.add(meal)
    session.commit()
    return meal


def list_meals(session: Session, limit: int = 50, offset: int = 0) -> list[Meal]:
    stmt = (
        select(Meal)
        .options(
            selectinload(Meal.ingredients)
            .joinedload(MealIngredient.canonical)
            .joinedload(CanonicalIngredient.allergen_group)
        )
        .order_by(Meal.eaten_at.desc(), Meal.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(session.scalars(stmt))


def delete_meal(session: Session, meal_id: int) -> bool:
    meal = session.get(Meal, meal_id)
    if meal is None:
        return False
    session.delete(meal)
    session.commit()
    return True
