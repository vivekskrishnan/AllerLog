"""Synthetic food/reaction logs with KNOWN planted triggers, to measure the analysis.

Real logs have no ground truth, so accuracy can only be measured on simulated ones. The
simulation is deliberately messy: foods come in dishes (so they travel together), meals
overlap in time, reactions also happen for no food reason, some reactions are never logged,
and some arrive outside the 0.5-6 h window.
"""
import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from app.models.analysis import MealObs, ReactionObs

# Dishes: the foods (group-level features) that come together.
DISHES: list[set[str]] = [
    {"wheat", "milk", "tomato"},            # pizza / pasta
    {"wheat", "egg", "milk"},               # pancakes
    {"wheat", "tomato", "chicken"},         # chicken sandwich
    {"soy", "rice", "chicken"},             # stir fry
    {"soy", "rice", "carrot"},              # tofu bowl
    {"rice", "chicken", "onion"},
    {"rice", "fish", "soy"},                # sushi-ish
    {"egg", "potato", "onion"},
    {"milk", "oat", "banana"},              # porridge
    {"peanut", "rice", "chicken"},          # satay
    {"peanut", "wheat", "soy"},             # noodles
    {"shellfish", "rice", "onion"},
    {"shellfish", "wheat", "milk"},
    {"tree nut", "oat", "banana"},
    {"sesame", "wheat", "chicken"},
    {"potato", "chicken", "carrot"},
    {"apple", "milk"},
    {"tomato", "onion", "carrot"},
    {"fish", "potato"},
    {"banana", "oat"},
]
# Rarely eaten foods get low weight so some triggers are sparse.
RARE = {"shellfish": 0.35, "tree nut": 0.35, "sesame": 0.35, "fish": 0.6, "peanut": 0.6}
EXTRAS = ["tomato", "onion", "carrot", "apple", "banana", "potato", "rice", "chicken"]


@dataclass
class Scenario:
    name: str
    triggers: dict[str, float]  # feature -> P(reaction | exposure)
    days: int = 90
    background_per_day: float = 0.03  # reactions with no food cause
    unlogged: float = 0.08  # share of reactions the user never logs
    outside_window: float = 0.05  # share of food reactions that start > 6 h after the meal
    snack_rate: float = 0.3


@dataclass
class Sim:
    meals: list[MealObs]
    reactions: list[ReactionObs]
    caused: dict[int, bool]  # meal id -> did this meal truly cause a (possibly unlogged) reaction
    triggers: set[str]
    start: datetime
    end: datetime
    features: set[str] = field(default_factory=set)


def _dish(rng: random.Random) -> set[str]:
    while True:
        d = rng.choice(DISHES)
        if all(rng.random() < RARE.get(f, 1.0) for f in d & RARE.keys()):
            break
    foods = set(d)
    for _ in range(rng.choice([0, 0, 1, 2])):
        foods.add(rng.choice(EXTRAS))
    return foods


def simulate(sc: Scenario, seed: int, start: datetime | None = None) -> Sim:
    rng = random.Random(seed)
    start = start or datetime(2026, 1, 1)
    meals: list[MealObs] = []
    reactions: list[ReactionObs] = []
    caused: dict[int, bool] = {}
    mid = 0
    for day in range(sc.days):
        slots = [(7, 9), (12, 14), (18, 20)]
        if rng.random() < sc.snack_rate:
            slots.append((15, 17))
        for lo, hi in slots:
            at = start + timedelta(days=day, hours=rng.uniform(lo, hi))
            foods = _dish(rng)
            mid += 1
            meals.append(MealObs(mid, at, frozenset(foods), frozenset(foods)))
            did = False
            for f in foods & sc.triggers.keys():
                if rng.random() < sc.triggers[f]:
                    did = True
            caused[mid] = did
            if did:
                if rng.random() < sc.outside_window:
                    delay = rng.uniform(6.2, 8.0)
                else:
                    delay = min(5.9, max(0.6, rng.gauss(2.2, 1.2)))
                if rng.random() >= sc.unlogged:
                    reactions.append(ReactionObs(at + timedelta(hours=delay), rng.randint(2, 4)))
        for _ in range(_poisson(rng, sc.background_per_day)):
            if rng.random() >= sc.unlogged:
                reactions.append(ReactionObs(start + timedelta(days=day, hours=rng.uniform(7, 23)),
                                             rng.randint(1, 3)))
    end = start + timedelta(days=sc.days, hours=6)
    reactions = [r for r in reactions if r.at <= end]
    return Sim(meals, sorted(reactions, key=lambda r: r.at), caused, set(sc.triggers),
               start, end, {f for d in DISHES for f in d} | set(EXTRAS))


def _poisson(rng: random.Random, lam: float) -> int:
    import math
    limit, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= limit:
            return k
        k += 1


# Scenarios used to measure accuracy. Fixed up front; not tuned per result.
SCENARIOS = [
    Scenario("one strong trigger (soy 80%)", {"soy": 0.8}),
    Scenario("one moderate trigger (milk 50%)", {"milk": 0.5}),
    Scenario("two triggers (wheat 70%, egg 70%)", {"wheat": 0.7, "egg": 0.7}),
    Scenario("rare trigger (shellfish 80%)", {"shellfish": 0.8}),
    Scenario("rare trigger (sesame 80%)", {"sesame": 0.8}),
    Scenario("no trigger at all", {}),
    Scenario("noisy log (peanut 60%, more background/unlogged)", {"peanut": 0.6},
             background_per_day=0.08, unlogged=0.2),
    Scenario("weak trigger (tomato 30%)", {"tomato": 0.3}),
    # Harder: little data, several triggers, heavy noise.
    Scenario("short log, 30 days (soy 80%)", {"soy": 0.8}, days=30),
    Scenario("short log, 21 days (wheat 80%)", {"wheat": 0.8}, days=21),
    Scenario("three triggers (soy 60%, milk 60%, peanut 60%)",
             {"soy": 0.6, "milk": 0.6, "peanut": 0.6}),
    Scenario("very noisy (egg 50%, 0.15 bg/day, 30% unlogged)", {"egg": 0.5},
             background_per_day=0.15, unlogged=0.3, outside_window=0.15),
    Scenario("no trigger, very noisy", {}, background_per_day=0.2, unlogged=0.3),
]
