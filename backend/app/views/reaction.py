"""View layer for reactions: request/response shapes and the presenter."""
from datetime import datetime, timezone

from pydantic import BaseModel, Field

from app.models.reaction import Reaction, Symptom
from app.models.reaction_logging import needs_medical_attention


class ReactionCreate(BaseModel):
    # Ranges and emptiness are checked in the model layer so messages stay readable.
    symptom_ids: list[int] = Field(max_length=30)
    severity: int
    occurred_at: datetime | None = Field(default=None, description="Defaults to now; ISO 8601")
    notes: str | None = Field(default=None, max_length=2000)


class SymptomOut(BaseModel):
    id: int
    name: str


class ReactionOut(BaseModel):
    id: int
    occurred_at: datetime  # always UTC, serialized with a Z suffix
    severity: int
    notes: str | None
    symptoms: list[SymptomOut]
    needs_medical_attention: bool  # BR-14


def present_symptom(s: Symptom) -> SymptomOut:
    return SymptomOut(id=s.id, name=s.name)


def present_reaction(r: Reaction) -> ReactionOut:
    return ReactionOut(
        id=r.id,
        occurred_at=r.occurred_at.replace(tzinfo=timezone.utc),
        severity=r.severity,
        notes=r.notes,
        symptoms=[present_symptom(s) for s in r.symptoms],
        needs_medical_attention=needs_medical_attention(r),
    )
