"""Model layer: ORM tables (this package) and domain logic (normalizer, text, *_logging, review)."""
from app.models.ingredient import AllergenGroup, CanonicalIngredient, IngredientAlias
from app.models.meal import Meal, MealIngredient
from app.models.reaction import Reaction, Symptom

__all__ = [
    "AllergenGroup", "CanonicalIngredient", "IngredientAlias",
    "Meal", "MealIngredient",
    "Reaction", "Symptom",
]
