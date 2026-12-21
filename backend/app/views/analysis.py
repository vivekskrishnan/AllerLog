"""View layer for the analysis: response shapes and presenters."""
from pydantic import BaseModel, Field

from app.models.analysis import FeatureStats, Model, Prediction

DISCLAIMER = (
    "These are statistical patterns in your own log, not a diagnosis. "
    "Talk to a doctor or allergist before changing your diet."
)

VERDICT_ORDER = {"likely_trigger": 0, "possible": 1, "unlikely": 2, "insufficient_data": 3}


class FeatureOut(BaseModel):
    name: str
    verdict: str  # likely_trigger | possible | unlikely | insufficient_data
    confidence: str | None  # low | medium | high
    reaction_probability: float  # model estimate: chance a reaction follows eating it
    exposures: int
    reactions_following: int
    rate: float
    baseline_rate: float
    lift: float | None
    mean_severity: float | None
    q_value: float | None
    eaten_with: list[str]


class SummaryOut(BaseModel):
    meals: int
    reactions: int
    observed_days: float
    baseline_reactions_per_week: float  # reactions not explained by any food
    pending_meals: int  # meals skipped because an ingredient is unresolved (BR-8)
    ready: bool  # enough data to say anything at all


class AnalysisOut(BaseModel):
    summary: SummaryOut
    groups: list[FeatureOut]
    ingredients: list[FeatureOut]
    disclaimer: str = DISCLAIMER


class PredictRequest(BaseModel):
    ingredients: str = Field(min_length=1, max_length=2000, description="Comma-separated")


class DriverOut(BaseModel):
    name: str
    probability: float


class PredictionOut(BaseModel):
    risk: float
    level: str  # low | elevated | high
    drivers: list[DriverOut]
    no_data: list[str]  # never eaten before: unknown, not safe
    unresolved: list[str]  # not recognised: never counted as safe (BR-8)
    background: float
    based_on_meals: int
    disclaimer: str = DISCLAIMER


def present_feature(s: FeatureStats) -> FeatureOut:
    return FeatureOut(
        name=s.name, verdict=s.verdict, confidence=s.confidence,
        reaction_probability=round(s.reaction_probability, 3),
        exposures=s.exposures, reactions_following=s.reactions_following,
        rate=round(s.rate, 3), baseline_rate=round(s.baseline_rate, 3), lift=s.lift,
        mean_severity=s.mean_severity,
        q_value=round(s.q_value, 4) if s.q_value is not None else None,
        eaten_with=s.eaten_with,
    )


def _ranked(model: Model) -> list[FeatureOut]:
    rows = sorted(
        model.stats.values(),
        key=lambda s: (VERDICT_ORDER[s.verdict], -s.reaction_probability, -s.exposures, s.name),
    )
    return [present_feature(s) for s in rows]


def present_analysis(groups: Model, ingredients: Model) -> AnalysisOut:
    return AnalysisOut(
        summary=SummaryOut(
            meals=groups.meals,
            reactions=groups.reactions,
            observed_days=round(groups.observed_hours / 24, 1),
            baseline_reactions_per_week=round(groups.baseline_per_hour * 24 * 7, 2),
            pending_meals=groups.pending_meals,
            ready=groups.meals >= 5 and groups.reactions >= 2,
        ),
        groups=_ranked(groups),
        ingredients=_ranked(ingredients),
    )


def present_prediction(p: Prediction, unresolved: list[str], model: Model) -> PredictionOut:
    return PredictionOut(
        risk=p.risk, level=p.level,
        drivers=[DriverOut(name=n, probability=pr) for n, pr in p.drivers],
        no_data=p.no_data, unresolved=unresolved, background=p.background,
        based_on_meals=model.meals,
    )
