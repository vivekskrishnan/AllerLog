"""Ingredient normalization pipeline: raw text -> canonical ingredient -> allergen group.

Stages (each runs only if the previous did not resolve the input):
  1. clean            (app.text)
  2. exact alias match
  3. derivative keyword rules
  4. fuzzy match      (>= 90 auto-accept, 75-89 suggestion only)
  5. LLM fallback     (Gemini, opt-in via use_llm; always a *suggestion*, BR-9)
  6. unresolved
"""
from dataclasses import dataclass
from typing import Literal

from rapidfuzz import fuzz, process
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AllergenGroup, CanonicalIngredient, IngredientAlias, llm
from app.models.text import candidates

AUTO_ACCEPT = 90
SUGGEST = 75
LLM_MIN_CONFIDENCE = 0.6  # below this the guess is dropped
MIN_FUZZY_LEN = 4  # very short strings produce noisy fuzzy matches

# Unambiguous derivative terms (BR-5). Deliberately excludes words like "butter"
# or "milk" that appear in false friends ("cocoa butter", "coconut milk"; BR-7).
DERIVATIVE_KEYWORDS = {
    "whey": "whey",
    "casein": "casein",
    "caseinate": "casein",
    "lactose": "lactose",
    "ghee": "ghee",
    "albumen": "egg",
    "albumin": "egg",
    "tahini": "sesame",
    "semolina": "wheat",
    "durum": "wheat",
}

Status = Literal["resolved", "suggested", "unresolved"]
Source = Literal["exact", "rule", "fuzzy", "llm", "none"]


@dataclass
class NormalizationResult:
    raw: str
    cleaned: str
    status: Status
    source: Source
    confidence: float
    canonical: CanonicalIngredient | None = None
    proposal: llm.Proposal | None = None  # a new ingredient the LLM suggests creating

    @property
    def allergen_group_name(self) -> str | None:
        if self.canonical and self.canonical.allergen_group:
            return self.canonical.allergen_group.name
        if self.proposal:
            return self.proposal.group
        return None


def _by_alias(session: Session, alias: str) -> CanonicalIngredient | None:
    row = session.scalar(select(IngredientAlias).where(IngredientAlias.alias == alias))
    return row.canonical if row else None


def _by_name(session: Session, name: str) -> CanonicalIngredient | None:
    return session.scalar(select(CanonicalIngredient).where(CanonicalIngredient.name == name))


def normalize(raw: str, session: Session, use_llm: bool = False) -> NormalizationResult:
    options = candidates(raw)
    if not options:
        return NormalizationResult(raw, "", "unresolved", "none", 0.0)
    primary = options[0]

    # Stage 2: exact alias match
    for option in options:
        hit = _by_alias(session, option)
        if hit:
            return NormalizationResult(raw, option, "resolved", "exact", 1.0, hit)

    # Stage 3: derivative keyword rules
    for option in options:
        for token in option.split():
            target = DERIVATIVE_KEYWORDS.get(token)
            hit = _by_name(session, target) if target else None
            if hit:
                return NormalizationResult(raw, option, "resolved", "rule", 0.95, hit)

    # Stage 4: fuzzy match
    if len(primary) >= MIN_FUZZY_LEN:
        aliases = list(session.scalars(select(IngredientAlias.alias)))
        match = process.extractOne(
            primary, aliases, scorer=fuzz.token_sort_ratio, score_cutoff=SUGGEST
        )
        if match:
            alias, score, _ = match
            hit = _by_alias(session, alias)
            status: Status = "resolved" if score >= AUTO_ACCEPT else "suggested"
            return NormalizationResult(raw, primary, status, "fuzzy", round(score / 100, 2), hit)

    # Stage 5: LLM fallback. Never auto-resolves: the user must confirm (BR-9).
    if use_llm and len(primary) >= 2:
        names = list(session.scalars(select(CanonicalIngredient.name).order_by(CanonicalIngredient.name)))
        groups = list(session.scalars(select(AllergenGroup.name).order_by(AllergenGroup.name)))
        guess = llm.classify_ingredient(primary, names, groups)
        if guess and guess.confidence >= LLM_MIN_CONFIDENCE:
            conf = round(guess.confidence, 2)
            if guess.canonical:
                hit = _by_name(session, guess.canonical)
                if hit:
                    return NormalizationResult(raw, primary, "suggested", "llm", conf, hit)
            elif guess.proposal:
                return NormalizationResult(
                    raw, primary, "suggested", "llm", conf, proposal=guess.proposal
                )

    # Stage 6: unresolved. Never treated as safe (BR-8).
    return NormalizationResult(raw, primary, "unresolved", "none", 0.0)
