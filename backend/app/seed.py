"""Seed data for the ingredient normalization pipeline. Idempotent.

Aliases are run through the same cleaner the normalizer uses, so stored aliases
always match the cleaned form of user input.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AllergenGroup, CanonicalIngredient, IngredientAlias, Symptom
from app.models.text import clean_text

GROUPS = {
    "milk": "Dairy and milk-derived ingredients",
    "egg": "Eggs and egg-derived ingredients",
    "fish": "Finned fish",
    "shellfish": "Crustaceans (shrimp, crab, lobster)",
    "mollusk": "Mollusks (clams, oysters, squid); kept apart from crustaceans (BR-4)",
    "tree nut": "Tree nuts",
    "peanut": "Peanuts (a legume, kept apart from tree nuts, BR-3)",
    "wheat": "Wheat and wheat-derived ingredients",
    "soy": "Soy and soy-derived ingredients",
    "sesame": "Sesame and sesame-derived ingredients",
}

SYMPTOMS = [
    "bloating", "congestion", "diarrhea", "dizziness", "fatigue", "headache", "hives",
    "itching", "nausea", "rash", "runny nose", "shortness of breath", "sneezing",
    "stomach pain", "swelling", "throat tightness", "vomiting", "wheezing",
]

# (canonical name, allergen group or None, is_derivative, [aliases])
# The canonical name is always added as an alias too.
INGREDIENTS: list[tuple[str, str | None, bool, list[str]]] = [
    # milk
    ("milk", "milk", False, ["cow milk", "whole milk", "skim milk", "dairy"]),
    ("butter", "milk", False, ["salted butter", "unsalted butter"]),
    ("cheese", "milk", False, ["cheddar", "mozzarella", "parmesan", "feta", "swiss cheese", "cream cheese"]),
    ("yogurt", "milk", False, ["yoghurt", "greek yogurt"]),
    ("cream", "milk", False, ["heavy cream", "sour cream", "half and half"]),
    ("ice cream", "milk", False, ["gelato"]),
    ("whey", "milk", True, ["whey protein"]),
    ("casein", "milk", True, ["caseinate", "sodium caseinate"]),
    ("lactose", "milk", True, []),
    ("ghee", "milk", True, ["clarified butter"]),
    # egg
    ("egg", "egg", False, ["egg white", "egg yolk", "albumen", "albumin", "scrambled egg", "fried egg"]),
    ("mayonnaise", "egg", False, ["mayo"]),
    # fish
    ("fish", "fish", False, ["white fish", "fish sauce"]),
    ("salmon", "fish", False, []),
    ("tuna", "fish", False, []),
    ("cod", "fish", False, []),
    ("anchovy", "fish", False, ["anchovies"]),
    # shellfish (crustaceans)
    ("shrimp", "shellfish", False, ["prawn"]),
    ("crab", "shellfish", False, []),
    ("lobster", "shellfish", False, []),
    # mollusks
    ("clam", "mollusk", False, []),
    ("oyster", "mollusk", False, []),
    ("squid", "mollusk", False, ["calamari"]),
    ("mussel", "mollusk", False, []),
    ("scallop", "mollusk", False, []),
    # tree nuts
    ("almond", "tree nut", False, ["almond milk", "almond flour", "almond butter"]),
    ("walnut", "tree nut", False, []),
    ("cashew", "tree nut", False, ["cashew butter"]),
    ("pecan", "tree nut", False, []),
    ("pistachio", "tree nut", False, []),
    ("hazelnut", "tree nut", False, ["filbert"]),
    # peanut
    ("peanut", "peanut", False, ["peanut butter", "groundnut"]),
    ("peanut oil", "peanut", True, []),
    # wheat
    ("wheat", "wheat", False, ["wheat flour", "flour", "all purpose flour", "whole wheat",
                               "semolina", "durum", "durum wheat", "spelt"]),
    ("bread", "wheat", False, ["toast", "bun", "baguette"]),
    ("pasta", "wheat", False, ["spaghetti", "macaroni", "penne", "noodle"]),
    # soy
    ("soy", "soy", False, ["soya", "soybean", "soy bean", "edamame", "soy milk"]),
    ("tofu", "soy", False, ["bean curd"]),
    ("soy sauce", "soy", False, ["shoyu", "tamari"]),
    ("soy lecithin", "soy", True, ["lecithin soy", "soya lecithin"]),
    ("soybean oil", "soy", True, ["soy oil", "soya oil"]),
    # sesame
    ("sesame", "sesame", False, ["sesame seed", "tahini"]),
    ("sesame oil", "sesame", True, []),
    # no allergen group
    ("chicken", None, False, ["chicken breast"]),
    ("beef", None, False, ["ground beef", "steak"]),
    ("pork", None, False, ["bacon", "ham"]),
    ("rice", None, False, ["white rice", "brown rice"]),
    ("potato", None, False, []),
    ("tomato", None, False, []),
    ("onion", None, False, []),
    ("garlic", None, False, []),
    ("carrot", None, False, []),
    ("lettuce", None, False, []),
    ("banana", None, False, []),
    ("apple", None, False, []),
    ("corn", None, False, []),
    ("oat", None, False, ["oats", "oatmeal", "oat milk"]),
    ("olive oil", None, False, []),
    ("sugar", None, False, []),
    ("salt", None, False, []),
    ("black pepper", None, False, ["pepper"]),
    # BR-7 false friends: pinned so fuzzy matching can never merge them into a group.
    ("coconut", None, False, ["coconut milk", "coconut oil"]),
    ("nutmeg", None, False, []),
    ("buckwheat", None, False, []),
    ("cocoa butter", None, False, []),
    ("shea butter", None, False, []),
    ("water chestnut", None, False, []),
]


def seed(session: Session) -> None:
    groups: dict[str, AllergenGroup] = {}
    for name, description in GROUPS.items():
        group = session.scalar(select(AllergenGroup).where(AllergenGroup.name == name))
        if group is None:
            group = AllergenGroup(name=name, description=description)
            session.add(group)
        groups[name] = group
    session.flush()

    for name, group_name, is_derivative, aliases in INGREDIENTS:
        canonical = session.scalar(select(CanonicalIngredient).where(CanonicalIngredient.name == name))
        if canonical is None:
            canonical = CanonicalIngredient(
                name=name,
                allergen_group_id=groups[group_name].id if group_name else None,
                is_derivative=is_derivative,
            )
            session.add(canonical)
            session.flush()
        # Dedupe here rather than relying on autoflush (SessionLocal has it off).
        for cleaned in dict.fromkeys(clean_text(raw) for raw in [name, *aliases]):
            exists = session.scalar(select(IngredientAlias).where(IngredientAlias.alias == cleaned))
            if exists is None:
                session.add(IngredientAlias(alias=cleaned, canonical_id=canonical.id, source="seed"))
        session.flush()

    existing_symptoms = set(session.scalars(select(Symptom.name)))
    for name in SYMPTOMS:
        if name not in existing_symptoms:
            session.add(Symptom(name=name))
    session.commit()
