"""Trigger analysis: hand-built cases, accuracy on simulated logs, and the API."""
import math
from datetime import datetime, timedelta

import pytest

from app.models import analysis as an
from app.models.timing import utcnow
from app.models.analysis import MealObs, ReactionObs, analyze, predict
from app.models.simulation import SCENARIOS, Scenario, simulate

T0 = datetime(2026, 1, 1, 8)


def meal(i, day, hour, *foods):
    fs = frozenset(foods)
    return MealObs(i, T0 + timedelta(days=day, hours=hour - 8), fs, fs)


def reaction(day, hour, sev=3):
    return ReactionObs(T0 + timedelta(days=day, hours=hour - 8), sev)


def planted(trigger="peanut", days=30, with_garlic=True, p_every=1):
    """Dinner daily; trigger in every other dinner and it always reacts 2 h later."""
    meals, reactions = [], []
    for d in range(days):
        has = d % 2 == 0
        foods = ["rice", "chicken"] + (["garlic"] if with_garlic else []) + ([trigger] if has else [])
        meals.append(meal(d, d, 19, *foods))
        if has:
            reactions.append(reaction(d, 21))
    return meals, reactions


# ---- hand-built cases ----------------------------------------------------------

def test_finds_the_planted_trigger_and_not_its_companions():
    meals, reactions = planted()
    m = analyze(meals, reactions, now=T0 + timedelta(days=31))
    assert m.stats["peanut"].verdict == "likely_trigger"
    assert m.stats["peanut"].reaction_probability > 0.8
    for innocent in ("rice", "chicken", "garlic"):
        assert m.stats[innocent].verdict != "likely_trigger", innocent


def test_naive_counts_follow_br17():
    meals, reactions = planted()
    s = analyze(meals, reactions, now=T0 + timedelta(days=31)).stats["peanut"]
    assert s.exposures == 15 and s.reactions_following == 15 and s.rate == 1.0
    assert s.baseline_rate == 0.0 and s.lift is None  # no baseline reactions: lift undefined


def test_explains_away_a_food_that_always_travels_with_the_trigger():
    # garlic is in EVERY dinner, peanut only in half: per-food rates blame garlic (rate 50%).
    meals, reactions = planted(with_garlic=True)
    m = analyze(meals, reactions, now=T0 + timedelta(days=31))
    assert m.stats["garlic"].rate == pytest.approx(0.5)  # the naive view is fooled
    assert m.stats["garlic"].verdict != "likely_trigger"  # the model is not


def test_unseparable_foods_are_possible_not_certain():
    # peanut and satay-sauce are ALWAYS eaten together: the data cannot say which one it is.
    meals, reactions = [], []
    for d in range(30):
        has = d % 2 == 0
        foods = ["rice"] + (["peanut", "satay sauce"] if has else [])
        meals.append(meal(d, d, 19, *foods))
        if has:
            reactions.append(reaction(d, 21))
    m = analyze(meals, reactions, now=T0 + timedelta(days=31))
    assert {m.stats[f].verdict for f in ("peanut", "satay sauce")} <= {"likely_trigger", "possible"}
    assert "satay sauce" in m.stats["peanut"].eaten_with


def test_too_little_data_is_insufficient_not_a_verdict():  # BR-18
    meals = [meal(1, 0, 19, "peanut"), meal(2, 1, 19, "peanut"), meal(3, 2, 19, "rice")]
    m = analyze(meals, [reaction(0, 21), reaction(1, 21)], now=T0 + timedelta(days=4))
    assert m.stats["peanut"].exposures == 2
    assert m.stats["peanut"].verdict == "insufficient_data"


def test_low_confidence_below_five_exposures():  # BR-18
    meals, reactions = planted(days=8)  # 4 peanut dinners
    m = analyze(meals, reactions, now=T0 + timedelta(days=9))
    assert m.stats["peanut"].confidence == "low"


def test_no_reactions_means_nothing_is_flagged():
    meals, _ = planted()
    m = analyze(meals, [], now=T0 + timedelta(days=31))
    assert all(s.verdict in ("unlikely", "insufficient_data") for s in m.stats.values())
    assert m.baseline_per_hour < 1e-6


def test_empty_input_is_safe():
    m = analyze([], [])
    assert m.stats == {} and m.meals == 0
    assert predict(m, {"peanut"}).no_data == ["peanut"]


def test_meals_with_unresolved_ingredients_are_skipped():  # BR-8
    meals, reactions = planted()
    meals.append(MealObs(99, T0 + timedelta(days=3), frozenset({"rice"}), frozenset({"rice"}), pending=2))
    m = analyze(meals, reactions, now=T0 + timedelta(days=31))
    assert m.pending_meals == 1 and m.meals == len(meals) - 1


def test_reactions_outside_every_window_are_not_blamed_on_foods():
    meals = [meal(d, d, 19, "rice", "peanut") for d in range(20)]
    reactions = [reaction(d, 19 + 9) for d in range(0, 20, 2)]  # 9 h later: outside 0.5-6 h
    s = analyze(meals, reactions, now=T0 + timedelta(days=21)).stats["peanut"]
    assert s.reactions_following == 0 and s.verdict != "likely_trigger"


# ---- prediction ------------------------------------------------------------------

def test_predict_scores_a_new_meal():
    meals, reactions = planted()
    m = analyze(meals, reactions, now=T0 + timedelta(days=31))
    risky = predict(m, {"rice", "peanut"})
    safe = predict(m, {"rice", "chicken"})
    assert risky.level == "high" and risky.drivers[0][0] == "peanut"
    assert safe.level == "low" and safe.risk < 0.1


def test_predict_never_treats_unknown_foods_as_safe():  # BR-8
    meals, reactions = planted()
    p = predict(analyze(meals, reactions, now=T0 + timedelta(days=31)), {"rice", "kiwi"})
    assert p.no_data == ["kiwi"]


def test_risk_is_noisy_or_of_the_foods():
    meals, reactions = planted()
    m = analyze(meals, reactions, now=T0 + timedelta(days=31))
    both = predict(m, {"peanut", "garlic"})
    expected = 1 - (1 - m.probability("peanut")) * (1 - m.probability("garlic"))
    assert both.risk == pytest.approx(expected, abs=0.002)


def test_benjamini_hochberg():
    q = an._bh({"a": 0.01, "b": 0.04, "c": 0.5})
    assert q["a"] == pytest.approx(0.03) and q["c"] == pytest.approx(0.5)
    assert q["a"] <= q["b"] <= q["c"]


# ---- accuracy on simulated logs (regression guard) -----------------------------------

def _score(sc: Scenario, seeds):
    exact = 0
    hits = total = oh = 0
    for seed in seeds:
        sim = simulate(sc, seed)
        m = analyze(sim.meals, sim.reactions, now=sim.end)
        flagged = {f for f, s in m.stats.items() if s.verdict == "likely_trigger"}
        exact += flagged == sim.triggers
        split = sim.start + (sim.end - sim.start) * 0.7
        pm = analyze([x for x in sim.meals if x.at <= split],
                     [r for r in sim.reactions if r.at <= split], now=split, tests=False)
        for x in (x for x in sim.meals if x.at > split):
            truth = sim.caused[x.id]
            hits += (predict(pm, set(x.groups)).risk >= an.RISK_HIGH) == truth
            true_p = 1 - math.prod(1 - sc.triggers.get(f, 0.0) for f in x.groups)
            oh += (true_p >= an.RISK_HIGH) == truth
            total += 1
    return exact / len(seeds), hits / total, oh / total


@pytest.mark.parametrize("name", [
    "one strong trigger (soy 80%)",
    "two triggers (wheat 70%, egg 70%)",
    "rare trigger (shellfish 80%)",
    "no trigger at all",
    "noisy log (peanut 60%, more background/unlogged)",
])
def test_detection_and_prediction_accuracy_on_simulated_logs(name):
    sc = next(s for s in SCENARIOS if s.name == name)
    exact, acc, oracle = _score(sc, range(9000, 9010))
    assert exact >= 0.9  # flags exactly the planted triggers in >= 90% of logs
    assert acc >= 0.9 or acc >= oracle - 0.03  # >= 90%, or within 3 pts of the theoretical best
    assert acc >= 0.85


# ---- API -----------------------------------------------------------------------------

def _iso(dt):
    return dt.isoformat() + "Z"


@pytest.fixture
def logged(client):
    """30 days: peanut dinner every other day, always followed by a reaction 2 h later."""
    sym = client.get("/api/symptoms").json()[0]["id"]
    base = utcnow().replace(minute=0, second=0, microsecond=0) - timedelta(days=32)
    for d in range(30):
        has = d % 2 == 0
        ing = "rice, chicken" + (", peanut" if has else "")
        at = base + timedelta(days=d, hours=19)
        assert client.post("/api/meals", json={"dish_name": "Dinner", "ingredients": ing,
                                               "eaten_at": _iso(at)}).status_code == 201
        if has:
            assert client.post("/api/reactions", json={
                "symptom_ids": [sym], "severity": 3, "occurred_at": _iso(at + timedelta(hours=2)),
            }).status_code == 201


def test_api_ranks_the_planted_trigger_first(client, logged):
    body = client.get("/api/analysis").json()
    assert body["summary"]["ready"] and body["summary"]["meals"] == 30
    top = body["groups"][0]
    assert top["name"] == "peanut" and top["verdict"] == "likely_trigger"
    assert any(i["name"] == "peanut" and i["verdict"] == "likely_trigger" for i in body["ingredients"])
    assert "not a diagnosis" in body["disclaimer"]


def test_api_predict(client, logged):
    risky = client.post("/api/analysis/predict", json={"ingredients": "rice, peanut"}).json()
    assert risky["level"] == "high" and risky["drivers"][0]["name"] == "peanut"
    safe = client.post("/api/analysis/predict", json={"ingredients": "rice, chicken"}).json()
    assert safe["level"] == "low"


def test_api_predict_flags_unrecognised_ingredients(client, logged):
    out = client.post("/api/analysis/predict", json={"ingredients": "rice, zzqx paste"}).json()
    assert out["unresolved"] == ["zzqx paste"]  # BR-8


def test_api_with_no_data_is_not_ready(client):
    body = client.get("/api/analysis").json()
    assert body["summary"]["ready"] is False and body["groups"] == []
