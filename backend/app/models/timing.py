"""Shared time handling for logged events (meals, reactions). All stored times are naive UTC."""
from datetime import datetime, timedelta, timezone

from app.models.errors import DomainError

FUTURE_TOLERANCE = timedelta(minutes=1)  # allows for small clock differences

# BR-15: a reaction is attributed to meals eaten this long before it began.
WINDOW_MIN = timedelta(minutes=30)
WINDOW_MAX = timedelta(hours=6)


def in_exposure_window(meal_time: datetime, reaction_time: datetime) -> bool:
    """True if a reaction began 0.5 to 6 hours after the meal (BR-15)."""
    return WINDOW_MIN <= reaction_time - meal_time <= WINDOW_MAX


def utcnow() -> datetime:
    """Naive UTC. SQLite has no timezone support, so all stored times are UTC."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def to_utc_naive(dt: datetime) -> datetime:
    """Aware datetimes are converted to UTC; naive ones are assumed to already be UTC."""
    if dt.tzinfo is None:
        return dt
    return dt.astimezone(timezone.utc).replace(tzinfo=None)


def resolve_event_time(
    value: datetime | None, label: str, error: type[DomainError] = DomainError
) -> datetime:
    """Blank means now. Times in the future are rejected (BR-13)."""
    now = utcnow()
    when = to_utc_naive(value) if value else now
    if when > now + FUTURE_TOLERANCE:
        raise error(f"{label} time can't be in the future.")
    return when
