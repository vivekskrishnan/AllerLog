from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import Meal, MealIngredient, meal_logging
from app.models.meal import utcnow
from app.models.meal_logging import MealError


def iso(dt: datetime) -> str:
    return dt.isoformat()


def make(client, dish="Pad Thai", ingredients="rice, 2 eggs, peanuts", **extra):
    return client.post("/api/meals", json={"dish_name": dish, "ingredients": ingredients, **extra})


# ---- model-level rules ------------------------------------------------------

def test_create_meal_normalizes_and_stores(session):
    meal = meal_logging.create_meal(session, "  Pad Thai ", "rice, 2 eggs, lecithin, dragonfruit")
    assert meal.name == "Pad Thai"
    rows = {i.raw_text: i for i in meal.ingredients}
    assert rows["2 eggs"].status == "resolved" and rows["2 eggs"].canonical.name == "egg"
    assert rows["lecithin"].status == "suggested"  # stored but not trusted (BR-9)
    assert rows["dragonfruit"].status == "unresolved" and rows["dragonfruit"].canonical_id is None
    assert [i.raw_text for i in meal.ingredients] == ["rice", "2 eggs", "lecithin", "dragonfruit"]


def test_eaten_at_defaults_to_now(session):
    before = utcnow()
    meal = meal_logging.create_meal(session, "Soup", "salt")
    assert before <= meal.eaten_at <= utcnow()


def test_aware_datetime_converted_to_utc(session):
    tz = timezone(timedelta(hours=-8))
    local = datetime.now(tz) - timedelta(hours=2)
    meal = meal_logging.create_meal(session, "Soup", "salt", eaten_at=local)
    expected = local.astimezone(timezone.utc).replace(tzinfo=None)
    assert meal.eaten_at == expected


def test_future_time_rejected(session):  # BR-13
    with pytest.raises(MealError, match="future"):
        meal_logging.create_meal(session, "Soup", "salt", eaten_at=datetime.now(timezone.utc) + timedelta(hours=1))
    assert session.query(Meal).count() == 0


def test_small_clock_skew_tolerated(session):
    meal_logging.create_meal(session, "Soup", "salt", eaten_at=datetime.now(timezone.utc) + timedelta(seconds=20))


@pytest.mark.parametrize("name,ingredients,msg", [
    ("   ", "salt", "dish name"),
    ("x" * 101, "salt", "at most 100"),
    ("Soup", " , ,", "at least one"),
    ("Soup", ",".join(["salt"] * 51), "At most 50"),
    ("Soup", "x" * 151, "at most 150"),
])
def test_rule_violations(session, name, ingredients, msg):
    with pytest.raises(MealError, match=msg):
        meal_logging.create_meal(session, name, ingredients)
    assert session.query(Meal).count() == 0  # nothing partially saved


def test_status_check_constraint(session):
    meal = Meal(name="x", eaten_at=utcnow())
    meal.ingredients.append(MealIngredient(raw_text="a", status="maybe", confidence=0))
    session.add(meal)
    with pytest.raises(IntegrityError):
        session.commit()


def test_delete_cascades_to_ingredients(session):
    meal = meal_logging.create_meal(session, "Soup", "salt, rice")
    assert session.query(MealIngredient).count() == 2
    assert meal_logging.delete_meal(session, meal.id) is True
    assert session.query(MealIngredient).count() == 0
    assert meal_logging.delete_meal(session, meal.id) is False


# ---- API --------------------------------------------------------------------

def test_create_and_list(client):
    res = make(client, "Pad Thai", "rice, 2 eggs, Soy Lecithin, peanuts, dragonfruit")
    assert res.status_code == 201
    body = res.json()
    assert body["name"] == "Pad Thai"
    assert body["allergen_groups"] == ["egg", "peanut", "soy"]
    assert body["unresolved_count"] == 1
    assert body["eaten_at"].endswith("Z") or body["eaten_at"].endswith("+00:00")

    listed = client.get("/api/meals").json()
    assert len(listed) == 1 and listed[0]["id"] == body["id"]
    egg = next(i for i in listed[0]["ingredients"] if i["raw"] == "2 eggs")
    assert egg["canonical"] == "egg" and egg["allergen_group"] == "egg" and egg["status"] == "resolved"
    lec = next(i for i in listed[0]["ingredients"] if i["raw"] == "Soy Lecithin")
    assert lec["is_derivative"] is True


def test_suggestions_not_counted_as_groups(client):
    body = make(client, "Bar", "lecithin").json()
    assert body["allergen_groups"] == []
    assert body["ingredients"][0]["status"] == "suggested"


def test_list_is_newest_eaten_first(client):
    now = datetime.now(timezone.utc)
    make(client, "Lunch", "rice", eaten_at=iso(now - timedelta(hours=5)))
    make(client, "Breakfast", "oats", eaten_at=iso(now - timedelta(hours=9)))
    make(client, "Dinner", "beef", eaten_at=iso(now - timedelta(hours=1)))
    assert [m["name"] for m in client.get("/api/meals").json()] == ["Dinner", "Lunch", "Breakfast"]


def test_eaten_at_with_offset_round_trips_as_utc(client):
    sent = datetime(2026, 12, 17, 12, 0, tzinfo=timezone(timedelta(hours=-8)))
    got = make(client, "Soup", "salt", eaten_at=iso(sent)).json()["eaten_at"]
    assert datetime.fromisoformat(got.replace("Z", "+00:00")) == sent


def test_pagination(client):
    for i in range(3):
        make(client, f"M{i}", "salt")
    assert len(client.get("/api/meals?limit=2").json()) == 2
    assert len(client.get("/api/meals?limit=2&offset=2").json()) == 1
    assert client.get("/api/meals?limit=0").status_code == 422
    assert client.get("/api/meals?limit=201").status_code == 422


def test_create_validation_errors(client):
    future = iso(datetime.now(timezone.utc) + timedelta(days=1))
    for payload in [
        {"dish_name": "", "ingredients": "salt"},
        {"dish_name": "  ", "ingredients": "salt"},
        {"dish_name": "Soup", "ingredients": " , "},
        {"dish_name": "Soup", "ingredients": "salt", "eaten_at": future},
        {"dish_name": "Soup", "ingredients": "salt", "eaten_at": "not a date"},
    ]:
        assert client.post("/api/meals", json=payload).status_code == 422, payload
    assert client.get("/api/meals").json() == []


def test_future_error_message_is_readable(client):
    future = iso(datetime.now(timezone.utc) + timedelta(days=1))
    res = make(client, eaten_at=future)
    assert res.json()["detail"] == "Meal time can't be in the future."


def test_delete(client):
    mid = make(client).json()["id"]
    assert client.delete(f"/api/meals/{mid}").status_code == 204
    assert client.get("/api/meals").json() == []
    assert client.delete(f"/api/meals/{mid}").status_code == 404


def test_preview_endpoint_saves_nothing(client):
    assert client.post("/api/normalize", json={"dish_name": "x", "ingredients": "egg"}).status_code == 200
    assert client.get("/api/meals").json() == []
