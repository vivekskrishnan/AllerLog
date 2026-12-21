"""View layer for the timeline: response shape and presenter."""
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel

from app.models.timeline import TimelineEntry
from app.views.meal import MealOut, present_meal
from app.views.reaction import ReactionOut, present_reaction


class TimelineEntryOut(BaseModel):
    kind: Literal["meal", "reaction"]
    at: datetime  # always UTC, serialized with a Z suffix
    meal: MealOut | None = None  # set when kind == "meal"
    reaction: ReactionOut | None = None  # set when kind == "reaction"
    candidate_meal_ids: list[int] = []  # reactions only: meals 0.5-6 h before (BR-15)


def present_entry(e: TimelineEntry) -> TimelineEntryOut:
    return TimelineEntryOut(
        kind=e.kind,
        at=e.at.replace(tzinfo=timezone.utc),
        meal=present_meal(e.meal) if e.meal else None,
        reaction=present_reaction(e.reaction) if e.reaction else None,
        candidate_meal_ids=list(e.candidate_meal_ids),
    )
