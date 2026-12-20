import pytest
from sqlalchemy.orm import Session

from app.models import CanonicalIngredient, IngredientAlias, MealIngredient
from app.models.ingredient import AllergenGroup


def make_meal(client, name="Bowl", ingredients="rice noodles, lecithin, dragonfruit"):
    res = client.post("/api/meals", json={"dish_name": name, "ingredients": ingredients})
    assert res.status_code == 201, res.text
    return res.json()


def pending(client):
    return client.get("/api/review").json()


def item(client, raw):
    return next(i for i in pending(client) if i["raw"] == raw)


def confirm(client, item_id, **body):
    return client.post(f"/api/review/{item_id}/confirm", json=body)


def group_id(engine, name):
    with Session(engine) as s:
        return s.query(AllergenGroup).filter_by(name=name).one().id


def ingredient_id(engine, name):
    with Session(engine) as s:
        return s.query(CanonicalIngredient).filter_by(name=name).one().id


# ---- listing ----------------------------------------------------------------

def test_pending_lists_suggested_and_unresolved(client):
    make_meal(client)
    by_raw = {i["raw"]: i for i in pending(client)}
    assert set(by_raw) == {"rice noodles", "lecithin", "dragonfruit"}
    assert by_raw["lecithin"]["status"] == "suggested"
    assert by_raw["lecithin"]["suggestion"]["name"] == "soy lecithin"
    assert by_raw["lecithin"]["suggestion"]["allergen_group"] == "soy"
    assert by_raw["dragonfruit"]["suggestion"] is None
    assert by_raw["dragonfruit"]["meal_name"] == "Bowl"


def test_resolved_items_not_listed(client):
    make_meal(client, ingredients="rice, 2 eggs")
    assert pending(client) == []


# ---- confirming a suggestion ------------------------------------------------

def test_accept_suggestion_creates_user_alias_and_resolves(client, engine):
    make_meal(client)
    res = confirm(client, item(client, "lecithin")["id"])
    assert res.status_code == 200
    assert res.json() == {"alias": "lecithin", "canonical": "soy lecithin", "also_fixed": 0}

    with Session(engine) as s:
        alias = s.query(IngredientAlias).filter_by(alias="lecithin").one()
        assert (alias.source, alias.confirmed, alias.confidence) == ("user", True, 1.0)

    meal = client.get("/api/meals").json()[0]
    lec = next(i for i in meal["ingredients"] if i["raw"] == "lecithin")
    assert lec["status"] == "resolved" and lec["canonical"] == "soy lecithin"
    assert "soy" in meal["allergen_groups"]  # now counted (BR-9)
    assert meal["unresolved_count"] == 2


def test_new_meals_use_the_confirmed_alias(client):
    make_meal(client)
    confirm(client, item(client, "lecithin")["id"])
    again = make_meal(client, "Later", "lecithin")
    assert again["ingredients"][0]["status"] == "resolved"
    assert again["ingredients"][0]["canonical"] == "soy lecithin"


# ---- fixing old meals -------------------------------------------------------

def test_confirm_fixes_other_stored_meals(client, engine):
    make_meal(client, "Monday", "rice noodles, salt")
    make_meal(client, "Tuesday", "rice noodles, salt")
    make_meal(client, "Wednesday", "Rice Noodles")
    items = [i for i in pending(client) if i["raw"].lower() == "rice noodles"]
    assert len(items) == 3

    res = confirm(
        client, items[0]["id"],
        new_ingredient={"name": "Rice Noodle", "allergen_group_id": None},
    )
    assert res.status_code == 200
    assert res.json()["also_fixed"] == 2
    assert pending(client) == []
    for meal in client.get("/api/meals").json():
        assert all(i["status"] == "resolved" for i in meal["ingredients"])


def test_old_meal_groups_update_after_confirm(client, engine):
    make_meal(client, "Old", "mystery paste")
    make_meal(client, "New", "mystery paste")
    sesame = ingredient_id(engine, "sesame")
    confirm(client, item(client, "mystery paste")["id"], canonical_id=sesame)
    meals = {m["name"]: m for m in client.get("/api/meals").json()}
    assert meals["Old"]["allergen_groups"] == ["sesame"]
    assert meals["New"]["allergen_groups"] == ["sesame"]
    assert meals["Old"]["unresolved_count"] == 0


def test_already_resolved_items_are_never_overwritten(client, engine):
    """BR-10: re-resolving pending items must not change items that are already resolved."""
    make_meal(client, "A", "2 eggs")  # the pipeline resolves this to 'egg'
    with Session(engine) as s:  # simulate a user-confirmed mapping the pipeline would never choose
        row = s.query(MealIngredient).filter_by(raw_text="2 eggs").one()
        row.canonical_id = s.query(CanonicalIngredient).filter_by(name="salt").one().id
        s.commit()

    make_meal(client, "B", "dragonfruit")  # confirming this triggers re-resolution of pending items
    res = confirm(client, item(client, "dragonfruit")["id"], canonical_id=ingredient_id(engine, "rice"))
    assert res.json()["also_fixed"] == 0

    meal_a = next(m for m in client.get("/api/meals").json() if m["name"] == "A")
    assert meal_a["ingredients"][0]["canonical"] == "salt"


def test_unrelated_pending_items_stay_pending(client):
    make_meal(client, "A", "rice noodles, dragonfruit")
    confirm(client, item(client, "rice noodles")["id"], new_ingredient={"name": "rice noodle"})
    assert [i["raw"] for i in pending(client)] == ["dragonfruit"]


# ---- rejecting --------------------------------------------------------------

def test_reject_makes_item_unresolved_without_alias(client, engine):
    make_meal(client)
    res = client.post(f"/api/review/{item(client, 'lecithin')['id']}/reject")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "unresolved" and body["suggestion"] is None
    with Session(engine) as s:
        assert s.query(IngredientAlias).filter_by(alias="lecithin").count() == 0


def test_rejected_suggestion_is_not_reoffered(client, engine):
    make_meal(client, "A", "lecithin")
    rejected = item(client, "lecithin")["id"]
    client.post(f"/api/review/{rejected}/reject")
    # an unrelated confirmation triggers re-resolution of all pending items
    make_meal(client, "B", "dragonfruit")
    confirm(client, item(client, "dragonfruit")["id"], canonical_id=ingredient_id(engine, "salt"))
    assert item(client, "lecithin")["status"] == "unresolved"


def test_reject_requires_a_suggestion(client):
    make_meal(client)
    assert client.post(f"/api/review/{item(client, 'dragonfruit')['id']}/reject").status_code == 409


# ---- picking / creating -----------------------------------------------------

def test_pick_existing_ingredient_for_unresolved_item(client, engine):
    make_meal(client, "A", "rice noodles")
    res = confirm(client, item(client, "rice noodles")["id"], canonical_id=ingredient_id(engine, "rice"))
    assert res.json()["canonical"] == "rice"
    assert client.get("/api/meals").json()[0]["ingredients"][0]["canonical"] == "rice"


def test_create_new_ingredient_with_group(client, engine):
    make_meal(client, "A", "Cashew Cream")
    res = confirm(
        client, item(client, "Cashew Cream")["id"],
        new_ingredient={"name": "  Cashew   Cream ", "allergen_group_id": group_id(engine, "tree nut")},
    )
    assert res.status_code == 200 and res.json()["canonical"] == "cashew cream"
    ing = client.get("/api/ingredients?q=cashew cream").json()[0]
    assert ing["allergen_group"] == "tree nut"
    assert client.get("/api/meals").json()[0]["allergen_groups"] == ["tree nut"]


def test_creating_duplicate_ingredient_conflicts(client):
    make_meal(client, "A", "dragonfruit")
    res = confirm(client, item(client, "dragonfruit")["id"], new_ingredient={"name": "Soy Lecithin"})
    assert res.status_code == 409 and "already exists" in res.json()["detail"]


def test_unknown_group_is_404(client):
    make_meal(client, "A", "dragonfruit")
    res = confirm(client, item(client, "dragonfruit")["id"],
                  new_ingredient={"name": "dragon", "allergen_group_id": 9999})
    assert res.status_code == 404


# ---- errors and atomicity ---------------------------------------------------

def test_unresolved_item_needs_a_choice(client):
    make_meal(client)
    res = confirm(client, item(client, "dragonfruit")["id"])
    assert res.status_code == 422 and "Choose an ingredient" in res.json()["detail"]


def test_both_choices_rejected(client, engine):
    make_meal(client)
    res = confirm(client, item(client, "dragonfruit")["id"],
                  canonical_id=ingredient_id(engine, "salt"), new_ingredient={"name": "x"})
    assert res.status_code == 422


def test_unknown_ids(client):
    assert confirm(client, 9999).status_code == 404
    assert client.post("/api/review/9999/reject").status_code == 404
    make_meal(client)
    assert confirm(client, item(client, "dragonfruit")["id"], canonical_id=9999).status_code == 404


def test_cannot_confirm_resolved_item_twice(client):
    make_meal(client)
    lec = item(client, "lecithin")["id"]
    assert confirm(client, lec).status_code == 200
    assert confirm(client, lec).status_code == 409


def test_alias_conflict_rolls_back_everything(client, engine):
    """A failed confirm must not leave a half-created ingredient behind."""
    make_meal(client, "A", "zzz thing")
    with Session(engine) as s:  # a trusted alias already claims this text, for a different ingredient
        milk = s.query(CanonicalIngredient).filter_by(name="milk").one()
        s.add(IngredientAlias(alias="zzz thing", canonical_id=milk.id))
        s.commit()
    res = confirm(client, item(client, "zzz thing")["id"], new_ingredient={"name": "brand new thing"})
    assert res.status_code == 409
    with Session(engine) as s:
        assert s.query(CanonicalIngredient).filter_by(name="brand new thing").count() == 0
        assert s.query(MealIngredient).filter_by(raw_text="zzz thing").one().status != "resolved"


def test_parenthetical_text_is_saved_in_cleaned_form(client):
    make_meal(client, "A", "lecithin (soy, corn)")
    res = confirm(client, item(client, "lecithin (soy, corn)")["id"])
    assert res.json()["alias"] == "soy corn lecithin"


# ---- catalog ----------------------------------------------------------------

def test_search_ingredients(client):
    names = [i["name"] for i in client.get("/api/ingredients?q=soy").json()]
    assert "soy" in names and "soy lecithin" in names and "milk" not in names
    assert names == sorted(names)
    assert len(client.get("/api/ingredients?limit=3").json()) == 3
    assert client.get("/api/ingredients?q=%25").json() == []  # '%' is literal, not a wildcard
    assert client.get("/api/ingredients?limit=0").status_code == 422


def test_allergen_groups_endpoint(client):
    names = [g["name"] for g in client.get("/api/allergen-groups").json()]
    assert len(names) == 10 and "mollusk" in names and names == sorted(names)
