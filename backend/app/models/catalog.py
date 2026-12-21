"""Ingredient catalog: creating, searching and listing canonical ingredients and groups."""
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.errors import Conflict, DomainError, NotFound
from app.models.ingredient import AllergenGroup, CanonicalIngredient, IngredientAlias
from app.models.text import clean_text

MAX_NAME_LEN = 100
MAX_GROUP_LEN = 50


@dataclass
class NewIngredient:
    name: str
    allergen_group_id: int | None = None  # None = no allergen group (BR-2: at most one)
    is_derivative: bool = False
    allergen_group_name: str | None = None  # find-or-create a group by name (overrides the id)


def get_or_create_group(session: Session, name: str) -> AllergenGroup:
    name = clean_text(name)
    if not name:
        raise DomainError("Provide an allergen group name.")
    if len(name) > MAX_GROUP_LEN:
        raise DomainError(f"Group name must be at most {MAX_GROUP_LEN} characters.")
    group = session.scalar(select(AllergenGroup).where(AllergenGroup.name == name))
    if group is None:
        group = AllergenGroup(name=name, description="Added from the review queue")
        session.add(group)
        session.flush()
    return group


def create_ingredient(session: Session, spec: NewIngredient) -> CanonicalIngredient:
    """Adds a canonical ingredient plus an alias for its own name. Does not commit."""
    name = clean_text(spec.name)
    if not name:
        raise DomainError("Provide an ingredient name.")
    if len(name) > MAX_NAME_LEN:
        raise DomainError(f"Ingredient name must be at most {MAX_NAME_LEN} characters.")
    if spec.allergen_group_name:
        spec = NewIngredient(
            spec.name, get_or_create_group(session, spec.allergen_group_name).id, spec.is_derivative
        )
    if spec.allergen_group_id is not None and session.get(AllergenGroup, spec.allergen_group_id) is None:
        raise NotFound("Allergen group not found.")

    taken = session.scalar(select(CanonicalIngredient).where(CanonicalIngredient.name == name))
    alias = session.scalar(select(IngredientAlias).where(IngredientAlias.alias == name))
    if taken or alias:
        raise Conflict(f"'{name}' already exists. Pick it from the list instead.")

    ingredient = CanonicalIngredient(
        name=name, allergen_group_id=spec.allergen_group_id, is_derivative=spec.is_derivative
    )
    ingredient.aliases.append(IngredientAlias(alias=name, source="user", confidence=1.0, confirmed=True))
    session.add(ingredient)
    session.flush()
    return ingredient


def search_ingredients(session: Session, q: str = "", limit: int = 20) -> list[CanonicalIngredient]:
    stmt = (
        select(CanonicalIngredient)
        .options(joinedload(CanonicalIngredient.allergen_group))
        .order_by(CanonicalIngredient.name)
        .limit(limit)
    )
    q = q.strip().lower()
    if q:
        stmt = stmt.where(CanonicalIngredient.name.contains(q, autoescape=True))
    return list(session.scalars(stmt))


def list_allergen_groups(session: Session) -> list[AllergenGroup]:
    return list(session.scalars(select(AllergenGroup).order_by(AllergenGroup.name)))
