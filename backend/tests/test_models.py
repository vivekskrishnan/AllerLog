import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import Base, make_engine
from app.models import AllergenGroup, CanonicalIngredient, IngredientAlias


@pytest.fixture
def session():  # empty DB, overrides conftest
    engine = make_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        yield s


def test_group_ingredient_alias_chain(session):
    soy = AllergenGroup(name="soy")
    lecithin = CanonicalIngredient(name="soy lecithin", allergen_group=soy, is_derivative=True)
    lecithin.aliases.append(IngredientAlias(alias="soya lecithin"))
    session.add(lecithin)
    session.commit()

    alias = session.query(IngredientAlias).one()
    assert alias.canonical.allergen_group.name == "soy"
    assert alias.canonical.is_derivative is True
    assert alias.source == "seed" and alias.confirmed is True


def test_ingredient_may_have_no_group(session):
    session.add(CanonicalIngredient(name="chicken"))
    session.commit()
    assert session.query(CanonicalIngredient).one().allergen_group is None


def test_alias_must_be_unique(session):
    a = CanonicalIngredient(name="soy")
    b = CanonicalIngredient(name="soy lecithin")
    a.aliases.append(IngredientAlias(alias="soya"))
    b.aliases.append(IngredientAlias(alias="soya"))
    session.add_all([a, b])
    with pytest.raises(IntegrityError):
        session.commit()


def test_invalid_source_rejected(session):
    c = CanonicalIngredient(name="soy")
    c.aliases.append(IngredientAlias(alias="soya", source="guess"))
    session.add(c)
    with pytest.raises(IntegrityError):
        session.commit()


def test_foreign_keys_enforced(session):
    session.add(IngredientAlias(alias="orphan", canonical_id=999))
    with pytest.raises(IntegrityError):
        session.commit()
