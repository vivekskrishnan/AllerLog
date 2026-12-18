import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db import get_session
from app.main import app


@pytest.fixture
def client(engine):
    def override():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[get_session] = override
    yield TestClient(app)  # no `with`: skip lifespan, the engine fixture already seeded
    app.dependency_overrides.clear()


def post(client, dish="Pad Thai", ingredients="rice noodles, peanuts"):
    return client.post("/api/normalize", json={"dish_name": dish, "ingredients": ingredients})


def test_normalize_happy_path(client):
    res = post(client, "Mystery Stir Fry", "Soy Lecithin, 2 eggs, lecithin (soy), chicken, dragonfruit zest")
    assert res.status_code == 200
    body = res.json()
    assert body["dish_name"] == "Mystery Stir Fry"
    by_raw = {i["raw"]: i for i in body["items"]}
    assert by_raw["Soy Lecithin"]["canonical"] == "soy lecithin"
    assert by_raw["Soy Lecithin"]["allergen_group"] == "soy"
    assert by_raw["Soy Lecithin"]["is_derivative"] is True
    assert by_raw["2 eggs"]["canonical"] == "egg"
    assert by_raw["lecithin (soy)"]["canonical"] == "soy lecithin"
    assert by_raw["chicken"]["allergen_group"] is None
    assert by_raw["dragonfruit zest"]["status"] == "unresolved"
    assert body["allergen_groups"] == ["egg", "soy"]
    assert body["unresolved_count"] == 1


def test_parenthetical_commas_stay_one_item(client):
    body = post(client, ingredients="lecithin (soy, corn), salt").json()
    assert len(body["items"]) == 2


def test_suggested_items_not_counted_as_groups(client):
    body = post(client, ingredients="lecithin").json()
    assert body["items"][0]["status"] == "suggested"
    assert body["allergen_groups"] == []


@pytest.mark.parametrize("payload", [
    {"dish_name": "", "ingredients": "salt"},
    {"dish_name": "Soup", "ingredients": ""},
    {"dish_name": "Soup", "ingredients": " , , "},
    {"dish_name": "   ", "ingredients": "salt"},
    {"ingredients": "salt"},
])
def test_validation_errors(client, payload):
    assert client.post("/api/normalize", json=payload).status_code == 422


def test_too_many_ingredients(client):
    assert post(client, ingredients=",".join(["salt"] * 51)).status_code == 422


def test_seed_is_idempotent_with_autoflush_off(tmp_path):
    """Regression: the app's SessionLocal has autoflush=False; seeding must still work, twice."""
    from sqlalchemy.orm import sessionmaker
    from app.db import Base, make_engine
    from app.models import IngredientAlias
    from app.seed import seed

    engine = make_engine(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    Session2 = sessionmaker(bind=engine, autoflush=False)
    with Session2() as s:
        seed(s)
        count = s.query(IngredientAlias).count()
    with Session2() as s:
        seed(s)
        assert s.query(IngredientAlias).count() == count
