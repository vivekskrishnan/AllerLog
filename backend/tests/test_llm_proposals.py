"""LLM proposals of NEW ingredients/groups: validation, review flow, migration."""
import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session

from app import db
from app.models import AllergenGroup, CanonicalIngredient, llm

CHOICES = ["milk", "peanut", "soy"]
GROUPS = ["milk", "peanut", "soy"]


def ans(**kw):
    kw.setdefault("confidence", 0.8)
    return llm._Answer(**kw)


# ---- validation of model output ----------------------------------------------

def test_validate_new_ingredient_with_new_specific_group():
    g = llm._validate(ans(action="new", canonical="Kiwi", group="Kiwi"), CHOICES, GROUPS)
    assert g.proposal == llm.Proposal("kiwi", "kiwi", False)


def test_validate_reuses_existing_group_name():
    g = llm._validate(ans(action="new", canonical="oat milk", group="Milk"), CHOICES, GROUPS)
    assert g.proposal.group == "milk"


def test_validate_new_without_group_is_non_allergen():
    g = llm._validate(ans(action="new", canonical="rice"), CHOICES, GROUPS)
    assert g.proposal.group is None


def test_validate_new_name_that_already_exists_maps_to_existing():
    g = llm._validate(ans(action="new", canonical="Peanut", group="x"), CHOICES, GROUPS)
    assert g.canonical == "peanut" and g.proposal is None


@pytest.mark.parametrize("kw", [
    dict(action="none"),
    dict(action="existing", canonical="made up"),
    dict(action="new", canonical=""),
    dict(action="new", canonical="x" * 101),
    dict(action="new", canonical="kiwi", group="g" * 51),
])
def test_validate_rejects_bad_output(kw):
    assert llm._validate(ans(**kw), CHOICES, GROUPS) is None


def test_validate_caps_confidence():
    assert llm._validate(ans(action="existing", canonical="soy", confidence=1.0), CHOICES, GROUPS).confidence == 0.9


# ---- end-to-end through the API ----------------------------------------------

@pytest.fixture
def propose_kiwi(monkeypatch):
    monkeypatch.setattr(
        llm, "classify_ingredient",
        lambda c, names, groups=None: llm.LlmGuess(0.8, proposal=llm.Proposal("kiwi", "kiwi", False)),
    )


def make_meal(client, ingredients="kiwi slices"):
    res = client.post("/api/meals", json={"dish_name": "Fruit", "ingredients": ingredients})
    assert res.status_code == 201, res.text
    return res.json()


def test_proposal_is_suggested_and_creates_nothing_yet(client, engine, propose_kiwi):
    meal = make_meal(client)
    ing = meal["ingredients"][0]
    assert (ing["status"], ing["canonical"], ing["is_new_proposal"]) == ("suggested", "kiwi", True)
    assert meal["allergen_groups"] == []  # BR-9: not counted until confirmed
    pend = client.get("/api/review").json()[0]
    assert pend["proposal"] == {"name": "kiwi", "allergen_group": "kiwi", "is_derivative": False}
    with Session(engine) as s:
        assert s.query(CanonicalIngredient).filter_by(name="kiwi").count() == 0
        assert s.query(AllergenGroup).filter_by(name="kiwi").count() == 0


def test_confirming_proposal_creates_ingredient_group_and_fixes_others(client, engine, propose_kiwi):
    make_meal(client, "kiwi slices")
    make_meal(client, "kiwi slices")
    first = client.get("/api/review").json()[0]
    res = client.post(f"/api/review/{first['id']}/confirm", json={})
    assert res.status_code == 200, res.text
    assert res.json()["also_fixed"] == 1
    assert client.get("/api/review").json() == []
    with Session(engine) as s:
        kiwi = s.query(CanonicalIngredient).filter_by(name="kiwi").one()
        assert kiwi.allergen_group.name == "kiwi"


def test_rejecting_proposal_clears_it(client, propose_kiwi):
    make_meal(client)
    item = client.get("/api/review").json()[0]
    res = client.post(f"/api/review/{item['id']}/reject")
    assert res.status_code == 200
    out = client.get("/api/review").json()[0]
    assert out["status"] == "unresolved" and out["proposal"] is None


def test_choosing_existing_ingredient_discards_proposal(client, engine, propose_kiwi):
    make_meal(client)
    item = client.get("/api/review").json()[0]
    with Session(engine) as s:
        soy = s.query(CanonicalIngredient).filter_by(name="soy").one().id
    assert client.post(f"/api/review/{item['id']}/confirm", json={"canonical_id": soy}).status_code == 200
    with Session(engine) as s:
        assert s.query(CanonicalIngredient).filter_by(name="kiwi").count() == 0


def test_create_with_new_group_name(client, engine):
    make_meal(client, "zzqx")
    item = client.get("/api/review").json()[0]
    body = {"new_ingredient": {"name": "mustard seed", "allergen_group_name": "Mustard"}}
    assert client.post(f"/api/review/{item['id']}/confirm", json=body).status_code == 200
    with Session(engine) as s:
        assert s.query(CanonicalIngredient).filter_by(name="mustard seed").one().allergen_group.name == "mustard"


# ---- migration of an existing database ---------------------------------------

def test_ensure_columns_upgrades_old_table():
    eng = create_engine("sqlite://")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE meal_ingredients (id INTEGER PRIMARY KEY, raw_text TEXT)"))
    db.ensure_columns(eng)
    db.ensure_columns(eng)  # idempotent
    cols = {c["name"] for c in inspect(eng).get_columns("meal_ingredients")}
    assert {"proposed_name", "proposed_group", "proposed_is_derivative"} <= cols


# ---- resilience --------------------------------------------------------------

def test_failures_are_retried_and_not_cached(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "GEMINI_API_KEY", "k")
    monkeypatch.setattr(llm, "RETRY_DELAY", 0)
    llm._cache.clear()
    calls = []

    class Resp:
        text = '{"action":"existing","canonical":"soy","confidence":0.8}'

    class Models:
        def generate_content(self, **kw):
            calls.append(1)
            if len(calls) <= 3:
                raise RuntimeError("503")
            return Resp()

    monkeypatch.setattr(llm, "_get_client", lambda: type("C", (), {"models": Models()})())
    assert llm.classify_ingredient("tofu", CHOICES, GROUPS) is None  # 3 attempts all fail
    assert llm.classify_ingredient("tofu", CHOICES, GROUPS).canonical == "soy"  # not cached
    assert llm.classify_ingredient("tofu", CHOICES, GROUPS).canonical == "soy"  # now cached
    assert len(calls) == 4
