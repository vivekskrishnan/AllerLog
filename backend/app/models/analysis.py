"""Trigger analysis (Phase 4): which foods likely cause reactions, and how risky is a new meal.

Pure functions over plain observations (no database), so they are easy to test and simulate.

Why not just compare reaction rates per ingredient (BR-17)? Because meals overlap in time
and foods travel together: if garlic is in every pad thai and peanuts cause the reactions,
a per-ingredient rate blames garlic too. So the main model is a hazard model that lets every
active food compete to explain each reaction ("explaining away"):

    reaction rate at time t  =  baseline  +  sum of beta_f over foods f whose exposure
                                              window (0.5-6 h after a meal, BR-15) covers t

beta_f is fitted by maximum likelihood with a weak shrinkage prior (an EM / minorization
algorithm, pure Python). A food is a *likely trigger* only if dropping it from the model
significantly worsens the fit (likelihood-ratio test, Benjamini-Hochberg corrected) and the
minimum-data rules of BR-18 hold. The naive counts from BR-17 are still reported next to it
because they are easy to read.

A "feature" is a food's allergen group if it has one, else the ingredient itself. The same
engine also runs per canonical ingredient for drill-down.

Results are correlations, never diagnoses (BR-19).
"""
import math
from bisect import bisect_right
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.ingredient import CanonicalIngredient
from app.models.meal import Meal, MealIngredient
from app.models.reaction import Reaction
from app.models.timing import WINDOW_MAX, WINDOW_MIN, utcnow

WIN_MIN_H = WINDOW_MIN.total_seconds() / 3600  # 0.5
WIN_MAX_H = WINDOW_MAX.total_seconds() / 3600  # 6.0
WIN_LEN_H = WIN_MAX_H - WIN_MIN_H

MIN_EXPOSURES = 3  # BR-18: fewer than this is "insufficient data"
LOW_CONFIDENCE_BELOW = 5  # BR-18
MIN_FOLLOWING = 2  # a trigger needs at least this many exposures followed by a reaction
FDR = 0.05  # false discovery rate for "likely trigger"
POSSIBLE_Q = 0.25  # looser threshold for "possible"
MIN_TRIGGER_PROB = 0.2  # a trigger must cause a reaction in >= 20% of exposures
PRIOR_B = 2.0  # shrinkage: roughly 0.4 exposure-windows of "nothing happened"

RISK_ELEVATED = 0.15
RISK_HIGH = 0.40

Verdict = str  # likely_trigger | possible | unlikely | insufficient_data


@dataclass(frozen=True)
class MealObs:
    id: int
    at: datetime
    groups: frozenset[str]  # group-level features: allergen group, else the ingredient itself
    ingredients: frozenset[str]  # every canonical ingredient
    pending: int = 0  # ingredients not yet resolved: excluded from analysis (BR-8)


@dataclass(frozen=True)
class ReactionObs:
    at: datetime
    severity: int = 3


@dataclass
class FeatureStats:
    name: str
    exposures: int = 0
    reactions_following: int = 0  # exposures with >= 1 reaction in the window (BR-17)
    rate: float = 0.0
    baseline_rate: float = 0.0  # meals WITHOUT this feature followed by a reaction (BR-17)
    lift: float | None = None
    reaction_probability: float = 0.0  # model: P(reaction | eat it), explained-away
    q_value: float | None = None
    mean_severity: float | None = None
    verdict: Verdict = "insufficient_data"
    confidence: str | None = None  # low | medium | high
    eaten_with: list[str] = field(default_factory=list)  # near-always eaten together with these


@dataclass
class Model:
    """A fitted model: enough to rank triggers and score a new meal."""
    baseline_per_hour: float
    beta: dict[str, float]  # per feature, reactions per hour of exposure
    stats: dict[str, FeatureStats]
    meals: int
    reactions: int
    observed_hours: float
    pending_meals: int = 0

    def probability(self, feature: str) -> float:
        return _prob(self.beta.get(feature, 0.0))


def _prob(beta: float) -> float:
    """P(a reaction episode follows one exposure). A meal causes at most one episode, so the
    expected number of reactions per exposure (rate x window length) is itself the probability."""
    return min(1.0, beta * WIN_LEN_H)


# ---------------------------------------------------------------------------- intervals

def _merge(intervals: list[tuple[float, float]]) -> list[tuple[float, float]]:
    out: list[tuple[float, float]] = []
    for lo, hi in sorted(intervals):
        if out and lo <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], hi))
        else:
            out.append((lo, hi))
    return out


def _contains(merged: list[tuple[float, float]], starts: list[float], t: float) -> bool:
    i = bisect_right(starts, t) - 1
    return i >= 0 and merged[i][0] <= t <= merged[i][1]


# ---------------------------------------------------------------------------- fitting

@dataclass
class _Design:
    reaction_t: list[float]
    active: list[list[str]]  # per reaction: features whose exposure window covers it
    L0: float  # hours observed
    L: dict[str, float]  # per feature: hours exposed


def _fit(design: _Design, features: list[str], b: float = PRIOR_B, init: dict | None = None):
    """MAP fit by EM. Returns (lam0, beta, loglik)."""
    n = len(design.reaction_t)
    lam0 = (init or {}).get("lam0") or max(n, 1) / max(design.L0, 1.0) * 0.5
    beta = {g: (init or {}).get("beta", {}).get(g, 0.05) for g in features}
    act = [[g for g in a if g in beta] for a in design.active]
    prev = -math.inf
    for _ in range(400):
        sum0 = 0.0
        sums = dict.fromkeys(features, 0.0)
        for a in act:
            denom = lam0 + sum(beta[g] for g in a)
            sum0 += lam0 / denom
            for g in a:
                sums[g] += beta[g] / denom
        lam0 = max(sum0 / design.L0, 1e-9)
        for g in features:
            beta[g] = sums[g] / (design.L[g] + b) if design.L[g] > 0 else 0.0
        ll = _loglik(design, act, lam0, beta)
        if ll - prev < 1e-9 * (1 + abs(ll)):
            break
        prev = ll
    return lam0, beta, ll


def _loglik(design: _Design, act: list[list[str]], lam0: float, beta: dict[str, float]) -> float:
    ll = -lam0 * design.L0 - sum(beta[g] * design.L[g] for g in beta)
    for a in act:
        ll += math.log(lam0 + sum(beta[g] for g in a))
    return ll


def _bh(pvalues: dict[str, float]) -> dict[str, float]:
    """Benjamini-Hochberg adjusted p-values (q-values)."""
    items = sorted(pvalues.items(), key=lambda kv: kv[1])
    m = len(items)
    q, running = {}, 1.0
    for rank, (name, p) in reversed(list(enumerate(items, start=1))):
        running = min(running, p * m / rank)
        q[name] = running
    return q


def analyze(
    meals: list[MealObs],
    reactions: list[ReactionObs],
    level: str = "groups",
    now: datetime | None = None,
    tests: bool = True,
) -> Model:
    """Fit the model at `level` ("groups" or "ingredients").

    `tests=False` skips the significance tests (verdicts stay "insufficient_data"); that is
    enough for scoring a meal and much faster."""
    usable = [m for m in meals if m.pending == 0]
    pending_meals = len(meals) - len(usable)
    feats_of = (lambda m: m.groups) if level == "groups" else (lambda m: m.ingredients)
    all_features = sorted({f for m in usable for f in feats_of(m)})

    times = [m.at for m in meals] + [r.at for r in reactions]
    if not times:
        return Model(0.0, {}, {}, 0, 0, 0.0)
    t_ref = min(times)
    hours = lambda d: (d - t_ref).total_seconds() / 3600  # noqa: E731
    t0 = 0.0
    t1 = max(max((hours(m.at) + WIN_MAX_H for m in meals), default=0.0),
             max((hours(r.at) for r in reactions), default=0.0))
    if now is not None:
        t1 = min(t1, max(hours(now), max((hours(r.at) for r in reactions), default=0.0)))
    t1 = max(t1, t0 + 1.0)

    # Exposure windows per feature, clipped to the observed period.
    windows: dict[str, list[tuple[float, float]]] = {f: [] for f in all_features}
    for m in usable:
        lo, hi = hours(m.at) + WIN_MIN_H, hours(m.at) + WIN_MAX_H
        for f in feats_of(m):
            windows[f].append((lo, hi))
    merged = {f: _merge(w) for f, w in windows.items()}
    starts = {f: [lo for lo, _ in w] for f, w in merged.items()}
    L = {f: sum(max(0.0, min(hi, t1) - max(lo, t0)) for lo, hi in w) for f, w in merged.items()}

    rt = sorted(hours(r.at) for r in reactions)
    design = _Design(
        reaction_t=rt,
        active=[[f for f in all_features if _contains(merged[f], starts[f], t)] for t in rt],
        L0=t1 - t0,
        L=L,
    )

    lam0, beta, _ = _fit(design, all_features)
    stats = _naive_stats(usable, reactions, feats_of, all_features)
    for f in all_features:
        stats[f].reaction_probability = _prob(beta[f])

    # Likelihood-ratio test per testable feature: does dropping it hurt the fit?
    testable = (
        [f for f in all_features if stats[f].exposures >= MIN_EXPOSURES] if tests else []
    )
    pvals: dict[str, float] = {}
    act_full = [[g for g in a] for a in design.active]
    for f in testable:
        rest = [g for g in all_features if g != f]
        lam_r, beta_r, _ = _fit(design, rest, init={"lam0": lam0, "beta": beta})
        act_r = [[g for g in a if g != f] for a in act_full]
        # Compare plain (un-penalised) likelihoods at each model's own estimates.
        ll_r = _loglik(design, act_r, lam_r, beta_r)
        ll_f = _loglik(design, act_full, lam0, beta)
        d = max(0.0, 2 * (ll_f - ll_r))
        pvals[f] = 0.5 * math.erfc(math.sqrt(d / 2)) if d > 0 else 1.0
    qvals = _bh(pvals) if pvals else {}

    co = _cooccurrence(usable, feats_of)
    for f in all_features:
        s = stats[f]
        s.q_value = qvals.get(f)
        _judge(s)
        # Foods that are (almost) always eaten together cannot be told apart: neither passes the
        # test on its own, so surface them as "possible" with the companion named.
        if (s.verdict == "unlikely" and co.get(f) and s.reactions_following >= MIN_FOLLOWING
                and s.rate >= max(0.3, 2 * s.baseline_rate)):
            s.verdict = "possible"
        if s.verdict in ("likely_trigger", "possible"):
            s.eaten_with = co.get(f, [])

    return Model(
        baseline_per_hour=lam0,
        beta=beta,
        stats=stats,
        meals=len(usable),
        reactions=len(reactions),
        observed_hours=design.L0,
        pending_meals=pending_meals,
    )


def _judge(s: FeatureStats) -> None:
    """Verdict and confidence from the minimum-data rules (BR-18) and the test."""
    if s.exposures < MIN_EXPOSURES or s.q_value is None:
        s.verdict, s.confidence = "insufficient_data", None
        return
    s.confidence = "low" if s.exposures < LOW_CONFIDENCE_BELOW else (
        "high" if s.exposures >= 8 and s.q_value < 0.01 else "medium"
    )
    if (s.q_value < FDR and s.reactions_following >= MIN_FOLLOWING
            and s.reaction_probability >= MIN_TRIGGER_PROB):
        s.verdict = "likely_trigger"
    elif s.q_value < POSSIBLE_Q and s.reactions_following >= MIN_FOLLOWING:
        s.verdict = "possible"
    else:
        s.verdict = "unlikely"


def _naive_stats(meals, reactions, feats_of, features) -> dict[str, FeatureStats]:
    """BR-17 counts: exposures, reactions-following, rate, baseline rate, lift."""
    rtimes = sorted(r.at for r in reactions)
    sev_by_time = {r.at: r.severity for r in reactions}

    def followed(m: MealObs) -> list[datetime]:
        return [t for t in rtimes if WIN_MIN_H <= (t - m.at).total_seconds() / 3600 <= WIN_MAX_H]

    hits = {m.id: followed(m) for m in meals}
    stats = {f: FeatureStats(f) for f in features}
    for f in features:
        s = stats[f]
        with_f = [m for m in meals if f in feats_of(m)]
        without = [m for m in meals if f not in feats_of(m)]
        s.exposures = len(with_f)
        s.reactions_following = sum(1 for m in with_f if hits[m.id])
        s.rate = s.reactions_following / s.exposures if s.exposures else 0.0
        s.baseline_rate = (sum(1 for m in without if hits[m.id]) / len(without)) if without else 0.0
        s.lift = round(s.rate / s.baseline_rate, 2) if s.baseline_rate > 0 else None
        sevs = [sev_by_time[t] for m in with_f for t in hits[m.id]]
        s.mean_severity = round(sum(sevs) / len(sevs), 1) if sevs else None
    return stats


def _cooccurrence(meals, feats_of) -> dict[str, list[str]]:
    """Features that appear in >= 90% of the meals containing a given feature."""
    counts: dict[str, int] = {}
    pair: dict[tuple[str, str], int] = {}
    for m in meals:
        fs = feats_of(m)
        for a in fs:
            counts[a] = counts.get(a, 0) + 1
            for b in fs:
                if a != b:
                    pair[(a, b)] = pair.get((a, b), 0) + 1
    out: dict[str, list[str]] = {}
    for (a, b), n in sorted(pair.items(), key=lambda kv: -kv[1]):
        if counts[a] >= MIN_EXPOSURES and n / counts[a] >= 0.9:
            out.setdefault(a, []).append(b)
    return {a: bs[:3] for a, bs in out.items()}


# ---------------------------------------------------------------------------- prediction

@dataclass
class Prediction:
    risk: float  # P(reaction 0.5-6 h after eating this), from the foods' fitted effects
    level: str  # low | elevated | high
    drivers: list[tuple[str, float]]  # (feature, its own probability), highest first
    no_data: list[str]  # foods never eaten before: unknown, not safe (BR-8)
    background: float  # chance of an unrelated reaction in the same window


def predict(model: Model, features: set[str]) -> Prediction:
    """Score a meal. Only foods with enough history can raise the risk; the rest are 'no data'."""
    drivers: list[tuple[str, float]] = []
    no_data: list[str] = []
    survive = 1.0  # noisy-OR: the meal is "clean" only if every food is
    for f in sorted(features):
        s = model.stats.get(f)
        if s is None or s.exposures < 1:
            no_data.append(f)
            continue
        p = model.probability(f)
        survive *= 1 - p
        if p >= 0.02:
            drivers.append((f, round(p, 3)))
    risk = 1 - survive
    level = "high" if risk >= RISK_HIGH else "elevated" if risk >= RISK_ELEVATED else "low"
    return Prediction(
        risk=round(risk, 3),
        level=level,
        drivers=sorted(drivers, key=lambda d: -d[1]),
        no_data=no_data,
        background=round(min(1.0, model.baseline_per_hour * WIN_LEN_H), 3),
    )


# ---------------------------------------------------------------------------- database

def feature_of(c: CanonicalIngredient) -> str:
    return c.allergen_group.name if c.allergen_group else c.name


def gather(session: Session) -> tuple[list[MealObs], list[ReactionObs]]:
    meals = []
    stmt = select(Meal).options(
        selectinload(Meal.ingredients)
        .joinedload(MealIngredient.canonical)
        .joinedload(CanonicalIngredient.allergen_group)
    )
    for m in session.scalars(stmt):
        resolved = [i.canonical for i in m.ingredients if i.status == "resolved" and i.canonical]
        meals.append(MealObs(
            id=m.id,
            at=m.eaten_at,
            groups=frozenset(feature_of(c) for c in resolved),
            ingredients=frozenset(c.name for c in resolved),
            pending=sum(1 for i in m.ingredients if i.status != "resolved"),
        ))
    reactions = [ReactionObs(r.occurred_at, r.severity) for r in session.scalars(select(Reaction))]
    return meals, reactions


def analyze_session(session: Session, level: str = "groups", tests: bool = True) -> Model:
    meals, reactions = gather(session)
    return analyze(meals, reactions, level, now=utcnow(), tests=tests)
