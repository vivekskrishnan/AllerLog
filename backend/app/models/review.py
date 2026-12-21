"""Review queue: resolve suggested/unresolved meal ingredients (BR-8, BR-9, BR-10).

Confirming a mapping saves it as a trusted `user` alias, then re-resolves every other
pending item from its raw text so older meals are fixed too. Items that are already
resolved are never touched, so confirmed mappings can't be overwritten (BR-10).
"""
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.catalog import NewIngredient, create_ingredient
from app.models.errors import Conflict, DomainError, NotFound
from app.models.ingredient import CanonicalIngredient, IngredientAlias
from app.models.meal import Meal, MealIngredient
from app.models.normalizer import normalize
from app.models.text import clean


@dataclass
class ConfirmOutcome:
    alias: str
    canonical: str
    also_fixed: int  # other stored items resolved by this confirmation


def list_pending(session: Session) -> list[MealIngredient]:
    stmt = (
        select(MealIngredient)
        .join(Meal)
        .where(MealIngredient.status != "resolved")
        .options(
            joinedload(MealIngredient.meal),
            joinedload(MealIngredient.canonical).joinedload(CanonicalIngredient.allergen_group),
        )
        .order_by(Meal.eaten_at.desc(), MealIngredient.id)
    )
    return list(session.scalars(stmt))


def reresolve_pending(session: Session) -> int:
    """Re-run normalization on pending items and promote any that now resolve.

    Only promotes to 'resolved'. Suggestions are never re-offered, so a rejected
    suggestion stays rejected. Returns how many items were resolved.
    """
    fixed = 0
    for item in list(session.scalars(select(MealIngredient).where(MealIngredient.status != "resolved"))):
        result = normalize(item.raw_text, session)
        if result.status == "resolved" and result.canonical is not None:
            item.canonical_id = result.canonical.id
            item.status = "resolved"
            item.confidence = result.confidence
            _clear_proposal(item)
            fixed += 1
    return fixed


def _clear_proposal(item: MealIngredient) -> None:
    item.proposed_name = item.proposed_group = None
    item.proposed_is_derivative = False


def _get_pending(session: Session, item_id: int) -> MealIngredient:
    item = session.get(MealIngredient, item_id)
    if item is None:
        raise NotFound("Ingredient not found.")
    if item.status == "resolved":
        raise Conflict("This ingredient is already resolved.")
    return item


def _accept_proposal(session: Session, item: MealIngredient) -> CanonicalIngredient:
    """Create the LLM-proposed ingredient (and its group, if new). Reuses it if it now exists."""
    existing = session.scalar(
        select(CanonicalIngredient).where(CanonicalIngredient.name == clean(item.proposed_name))
    )
    if existing is not None:
        return existing
    return create_ingredient(session, NewIngredient(
        name=item.proposed_name,
        allergen_group_name=item.proposed_group,
        is_derivative=item.proposed_is_derivative,
    ))


def confirm_item(
    session: Session,
    item_id: int,
    canonical_id: int | None = None,
    new_ingredient: NewIngredient | None = None,
) -> ConfirmOutcome:
    """Map a pending item to an ingredient.

    Give `canonical_id` to pick an existing ingredient, `new_ingredient` to create one,
    or neither to accept the current suggestion. All changes commit together or not at all.
    """
    try:
        if canonical_id is not None and new_ingredient is not None:
            raise DomainError("Choose an existing ingredient or create a new one, not both.")
        item = _get_pending(session, item_id)

        if new_ingredient is not None:
            target = create_ingredient(session, new_ingredient)
        else:
            target_id = canonical_id
            if target_id is None and item.status == "suggested":
                target_id = item.canonical_id
            if target_id is None and item.status == "suggested" and item.proposed_name:
                target = _accept_proposal(session, item)
            elif target_id is None:
                raise DomainError("Choose an ingredient to map this to.")
            else:
                target = session.get(CanonicalIngredient, target_id)
                if target is None:
                    raise NotFound("Ingredient not found.")

        alias_text = clean(item.raw_text)
        if not alias_text:
            raise DomainError("Nothing to map: the ingredient text is empty.")

        existing = session.scalar(select(IngredientAlias).where(IngredientAlias.alias == alias_text))
        if existing is None:
            session.add(IngredientAlias(
                alias=alias_text, canonical_id=target.id, source="user", confidence=1.0, confirmed=True,
            ))
        elif existing.canonical_id != target.id:
            if existing.confirmed:
                raise Conflict(f"'{alias_text}' already means '{existing.canonical.name}'.")
            existing.canonical_id = target.id
            existing.source, existing.confidence, existing.confirmed = "user", 1.0, True

        item.canonical_id = target.id
        item.status = "resolved"
        item.confidence = 1.0
        _clear_proposal(item)
        session.flush()  # make the new alias visible to the lookups below

        also_fixed = reresolve_pending(session)
        session.commit()
        return ConfirmOutcome(alias=alias_text, canonical=target.name, also_fixed=also_fixed)
    except Exception:
        session.rollback()
        raise


def reject_suggestion(session: Session, item_id: int) -> MealIngredient:
    """The suggestion was wrong: the item goes back to unresolved. No alias is created."""
    item = _get_pending(session, item_id)
    if item.status != "suggested":
        raise Conflict("There is no suggestion to reject.")
    item.canonical_id = None
    _clear_proposal(item)
    item.status = "unresolved"
    item.confidence = 0.0
    session.commit()
    return item
