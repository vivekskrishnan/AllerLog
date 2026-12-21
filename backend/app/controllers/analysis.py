"""Controller for the analysis: trigger ranking and meal risk prediction."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import analysis
from app.models.meal_logging import parse_ingredient_list
from app.models.normalizer import normalize
from app.views.analysis import (
    AnalysisOut, PredictionOut, PredictRequest, present_analysis, present_prediction,
)

router = APIRouter(prefix="/api/analysis", tags=["analysis"])


@router.get("", response_model=AnalysisOut)
def get_analysis(session: Session = Depends(get_session)):
    return present_analysis(
        analysis.analyze_session(session, "groups"),
        analysis.analyze_session(session, "ingredients"),
    )


@router.post("/predict", response_model=PredictionOut)
def predict_meal(body: PredictRequest, session: Session = Depends(get_session)):
    features, unresolved = set(), []
    for raw in parse_ingredient_list(body.ingredients):
        r = normalize(raw, session)  # deterministic only: a prediction never calls the LLM
        if r.status == "resolved" and r.canonical:
            features.add(analysis.feature_of(r.canonical))
        else:
            unresolved.append(raw)  # BR-8: never silently counted as safe
    model = analysis.analyze_session(session, "groups", tests=False)
    return present_prediction(analysis.predict(model, features), unresolved, model)
