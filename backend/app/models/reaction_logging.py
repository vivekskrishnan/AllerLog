"""Business rules for logging reactions (BR-12, BR-13, BR-14)."""
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.errors import DomainError, NotFound
from app.models.reaction import Reaction, Symptom
from app.models.timing import resolve_event_time

MIN_SEVERITY = 1
MAX_SEVERITY = 5
EMERGENCY_SEVERITY = 5  # BR-14
MAX_NOTES_LEN = 500


class ReactionError(DomainError):
    """A reaction-logging rule was violated."""


def needs_medical_attention(reaction: Reaction) -> bool:
    """BR-14: severe reactions show a notice to seek medical care."""
    return reaction.severity >= EMERGENCY_SEVERITY


def create_reaction(
    session: Session,
    symptom_ids: list[int],
    severity: int,
    occurred_at: datetime | None = None,
    notes: str | None = None,
) -> Reaction:
    if not MIN_SEVERITY <= severity <= MAX_SEVERITY:
        raise ReactionError(f"Severity must be between {MIN_SEVERITY} (mild) and {MAX_SEVERITY} (severe).")
    if not symptom_ids:
        raise ReactionError("Choose at least one symptom.")
    if len(set(symptom_ids)) != len(symptom_ids):
        raise ReactionError("Each symptom can only be listed once.")
    notes = (notes or "").strip() or None
    if notes and len(notes) > MAX_NOTES_LEN:
        raise ReactionError(f"Notes must be at most {MAX_NOTES_LEN} characters.")
    when = resolve_event_time(occurred_at, "Reaction", ReactionError)  # BR-13

    symptoms = list(session.scalars(select(Symptom).where(Symptom.id.in_(symptom_ids))))
    if len(symptoms) != len(symptom_ids):
        raise NotFound("One or more symptoms were not found.")

    reaction = Reaction(occurred_at=when, severity=severity, notes=notes, symptoms=symptoms)
    session.add(reaction)
    session.commit()
    return reaction


def list_reactions(session: Session, limit: int = 50, offset: int = 0) -> list[Reaction]:
    stmt = (
        select(Reaction)
        .options(selectinload(Reaction.symptoms))
        .order_by(Reaction.occurred_at.desc(), Reaction.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(session.scalars(stmt))


def delete_reaction(session: Session, reaction_id: int) -> bool:
    reaction = session.get(Reaction, reaction_id)
    if reaction is None:
        return False
    session.delete(reaction)
    session.commit()
    return True


def list_symptoms(session: Session) -> list[Symptom]:
    return list(session.scalars(select(Symptom).order_by(Symptom.name)))
