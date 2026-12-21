"""Gemini-backed ingredient classifier (normalizer stage 5).

For an ingredient the rules could not place, the model either
  - maps it to an EXISTING canonical ingredient, or
  - PROPOSES a new canonical ingredient, with an existing allergen group or a new,
    specific one (e.g. "kiwi" gets its own group rather than being forced into a broad one), or
  - says "none".

Only the ingredient string and catalog names are sent: no personal data (BR-22).
Every failure (no key, rate limit, network, bad output) returns None so the app degrades
to manual review (BR-21). Output is only ever a suggestion for the user to confirm (BR-9).
"""
import logging
import time
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field

from app import config
from app.models.text import clean_text

log = logging.getLogger(__name__)

MAX_LLM_CONFIDENCE = 0.9  # LLM guesses are never as trusted as exact/rule matches
RETRIES = 3  # the free tier often answers 503/429; back off and retry
RETRY_DELAY = 1.5  # seconds, doubled each retry
MAX_NAME_LEN = 100
MAX_GROUP_LEN = 50

PROMPT = """You help an allergy-tracking app classify a food ingredient string.

Choose ONE action:
1. "existing": the string IS (or is directly derived from) an ingredient in the canonical list.
   Put its exact name in "canonical".
2. "new": it is a real food/ingredient that is not in the list. Propose a short, singular,
   lowercase canonical name in "canonical" and decide its allergen group:
   - Use an existing group from the group list ONLY if the ingredient truly is that allergen
     or a derivative of it.
   - Otherwise propose a NEW, SPECIFIC group in "group" named after the allergen itself
     (e.g. kiwi -> "kiwi", mustard seed -> "mustard", celery root -> "celery"). Do not use
     vague umbrella groups such as "fruit", "vegetable", "spice" or "other".
   - If it is not a recognised allergen source (e.g. chicken, rice, carrot), set group to null.
   Set is_derivative true only for highly refined derivatives (oils, lecithin, extracts).
3. "none": not a food ingredient, or you cannot tell. Never guess to be helpful.

Rules:
- Never merge false friends: coconut is not a tree nut, nutmeg is not a nut, buckwheat is not
  wheat, cocoa butter / shea butter are not milk, water chestnut is not a tree nut.
- Peanut is separate from tree nuts. Crustaceans (shrimp, crab) are separate from mollusks.
- Translate or fix spelling for the proposed name when obvious.
- confidence is 0 to 1: how sure you are.

Ingredient: "{ingredient}"

Existing groups:
{groups}

Canonical ingredients:
{choices}
"""


class _Answer(BaseModel):
    action: Literal["existing", "new", "none"]
    canonical: str | None = None
    group: str | None = Field(default=None, description="Existing or new allergen group, or null")
    is_derivative: bool = False
    confidence: float = Field(ge=0, le=1)


@dataclass
class Proposal:
    """A new canonical ingredient (and maybe a new group) awaiting user confirmation."""
    name: str
    group: str | None
    is_derivative: bool


@dataclass
class LlmGuess:
    confidence: float
    canonical: str | None = None  # an existing canonical ingredient
    proposal: Proposal | None = None  # or a new one


_client = None
_cache: dict[tuple, LlmGuess | None] = {}


def is_enabled() -> bool:
    return bool(config.GEMINI_API_KEY)


def _get_client():
    global _client
    if _client is None:
        from google import genai
        _client = genai.Client(api_key=config.GEMINI_API_KEY)
    return _client


def classify_ingredient(
    cleaned: str, choices: list[str], groups: list[str] | None = None
) -> LlmGuess | None:
    groups = groups or []
    if not is_enabled() or not cleaned or not choices:
        return None
    key = (cleaned, tuple(choices), tuple(groups))
    if key in _cache:
        return _cache[key]
    try:
        guess = _ask(cleaned, choices, groups)
    except Exception as exc:  # noqa: BLE001 - any failure must degrade, never break logging
        log.warning("Gemini classification failed: %s", exc)
        return None  # not cached, so a later attempt can succeed
    _cache[key] = guess
    return guess


def _ask(cleaned: str, choices: list[str], groups: list[str]) -> LlmGuess | None:
    """Raises if the API stays unavailable. Returns None for an answer that is unusable."""
    contents = PROMPT.format(
        ingredient=cleaned,
        groups="\n".join(f"- {g}" for g in groups) or "(none)",
        choices="\n".join(f"- {c}" for c in choices),
    )
    for attempt in range(RETRIES):
        try:
            response = _get_client().models.generate_content(
                model=config.GEMINI_MODEL,
                contents=contents,
                config={
                    "response_mime_type": "application/json",
                    "response_schema": _Answer,
                    "temperature": 0,
                },
            )
            break
        except Exception:
            if attempt == RETRIES - 1:
                raise
            time.sleep(RETRY_DELAY * 2**attempt)
    try:
        answer = _Answer.model_validate_json(response.text)
    except Exception as exc:  # noqa: BLE001 - malformed output is a failure, not a crash
        log.warning("Gemini returned unusable output: %s", exc)
        return None
    return _validate(answer, choices, groups)


def _validate(answer: _Answer, choices: list[str], groups: list[str]) -> LlmGuess | None:
    """Never trust the model's strings: only accept names that check out."""
    confidence = min(answer.confidence, MAX_LLM_CONFIDENCE)
    existing = {c.lower(): c for c in choices}
    name = clean_text(answer.canonical or "")
    if answer.action == "none" or not name:
        return None
    if name in existing or answer.action == "existing":
        hit = existing.get(name)
        return LlmGuess(confidence, canonical=hit) if hit else None

    if len(name) > MAX_NAME_LEN:
        return None
    group = clean_text(answer.group or "") or None
    if group:
        known = {g.lower(): g for g in groups}
        group = known.get(group, group)
        if len(group) > MAX_GROUP_LEN:
            return None
    return LlmGuess(confidence, proposal=Proposal(name, group, answer.is_derivative))
