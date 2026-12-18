"""Model layer: ORM tables (this package) and domain logic (normalizer, text)."""
from app.models.ingredient import AllergenGroup, CanonicalIngredient, IngredientAlias

__all__ = ["AllergenGroup", "CanonicalIngredient", "IngredientAlias"]
