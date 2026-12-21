"""Timeline: meals and reactions merged in time order, with each reaction's candidate meals (BR-15)."""
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.errors import DomainError
from app.models.ingredient import CanonicalIngredient
from app.models.meal import Meal, MealIngredient
from app.models.reaction import Reaction
from app.models.timing import WINDOW_MAX, in_exposure_window, to_utc_naive

MAX_LIMIT = 500


class TimelineError(DomainError):
    """The timeline query was invalid."""


@dataclass
class TimelineEntry:
    kind: Literal["meal", "reaction"]
    at: datetime
    meal: Meal | None = None
    reaction: Reaction | None = None
    candidate_meal_ids: tuple[int, ...] = ()  # reactions only: meals inside the BR-15 window


def candidate_meals(reaction: Reaction, meals: list[Meal]) -> list[Meal]:
    """Meals eaten 0.5 to 6 hours before the reaction began, most recent first."""
    hits = [m for m in meals if in_exposure_window(m.eaten_at, reaction.occurred_at)]
    return sorted(hits, key=lambda m: m.eaten_at, reverse=True)


def build_timeline(
    session: Session,
    start: datetime | None = None,
    end: datetime | None = None,
    limit: int = 200,
) -> list[TimelineEntry]:
    """Meals and reactions between start and end (inclusive), newest first."""
    start = to_utc_naive(start) if start else None
    end = to_utc_naive(end) if end else None
    if start and end and start > end:
        raise TimelineError("Start must be before end.")
    if not 1 <= limit <= MAX_LIMIT:
        raise TimelineError(f"Limit must be between 1 and {MAX_LIMIT}.")

    meal_stmt = select(Meal).options(
        selectinload(Meal.ingredients)
        .joinedload(MealIngredient.canonical)
        .joinedload(CanonicalIngredient.allergen_group)
    )
    reaction_stmt = select(Reaction).options(selectinload(Reaction.symptoms))
    if end:
        meal_stmt = meal_stmt.where(Meal.eaten_at <= end)
        reaction_stmt = reaction_stmt.where(Reaction.occurred_at <= end)
    if start:
        reaction_stmt = reaction_stmt.where(Reaction.occurred_at >= start)
        # Meals up to 6 h before start can still be candidates for a reaction inside the range.
        meal_stmt = meal_stmt.where(Meal.eaten_at >= start - WINDOW_MAX)

    meals = list(session.scalars(meal_stmt))
    reactions = list(session.scalars(reaction_stmt))

    entries = [
        TimelineEntry("meal", m.eaten_at, meal=m)
        for m in meals
        if start is None or m.eaten_at >= start
    ]
    entries += [
        TimelineEntry(
            "reaction", r.occurred_at, reaction=r,
            candidate_meal_ids=tuple(m.id for m in candidate_meals(r, meals)),
        )
        for r in reactions
    ]
    # Newest first; a reaction sorts above a meal at the same instant.
    entries.sort(key=lambda e: (e.at, e.kind == "reaction"), reverse=True)
    return entries[:limit]
