"""View layer (API): request/response shapes and the presenter that turns model
results into the JSON the frontend renders."""
from pydantic import BaseModel, Field

from app.models.normalizer import NormalizationResult


class NormalizeRequest(BaseModel):
    dish_name: str = Field(min_length=1, max_length=100)
    ingredients: str = Field(min_length=1, max_length=2000, description="Comma-separated")


class IngredientResult(BaseModel):
    raw: str
    cleaned: str
    status: str  # resolved | suggested | unresolved
    source: str  # exact | rule | fuzzy | llm | none
    confidence: float
    canonical: str | None
    allergen_group: str | None
    is_derivative: bool
    is_new_proposal: bool  # AI proposes creating this ingredient; awaiting confirmation


class NormalizeResponse(BaseModel):
    dish_name: str
    items: list[IngredientResult]
    allergen_groups: list[str]  # groups found among resolved items
    unresolved_count: int  # BR-8: surfaced, never treated as safe


def present_ingredient(r: NormalizationResult) -> IngredientResult:
    return IngredientResult(
        raw=r.raw,
        cleaned=r.cleaned,
        status=r.status,
        source=r.source,
        confidence=r.confidence,
        canonical=r.canonical.name if r.canonical else (r.proposal.name if r.proposal else None),
        allergen_group=r.allergen_group_name,
        is_derivative=bool(
            (r.canonical and r.canonical.is_derivative) or (r.proposal and r.proposal.is_derivative)
        ),
        is_new_proposal=bool(r.proposal),
    )


def present_normalization(dish_name: str, results: list[NormalizationResult]) -> NormalizeResponse:
    items = [present_ingredient(r) for r in results]
    # Only resolved items count toward groups; suggestions need confirmation (BR-9).
    groups = sorted({i.allergen_group for i in items if i.status == "resolved" and i.allergen_group})
    return NormalizeResponse(
        dish_name=dish_name,
        items=items,
        allergen_groups=groups,
        unresolved_count=sum(1 for i in items if i.status == "unresolved"),
    )
