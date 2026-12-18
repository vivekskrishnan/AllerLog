"""Controller: validates the request, calls the model, hands the result to the view."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_session
from app.models.normalizer import normalize
from app.models.text import split_ingredients
from app.views.normalize import NormalizeRequest, NormalizeResponse, present_normalization

MAX_INGREDIENTS = 50

router = APIRouter(prefix="/api", tags=["normalize"])


@router.post("/normalize", response_model=NormalizeResponse)
def normalize_ingredients(body: NormalizeRequest, session: Session = Depends(get_session)):
    dish_name = body.dish_name.strip()
    raws = split_ingredients(body.ingredients)
    if not dish_name or not raws:
        raise HTTPException(422, "Provide a dish name and at least one ingredient.")
    if len(raws) > MAX_INGREDIENTS:
        raise HTTPException(422, f"At most {MAX_INGREDIENTS} ingredients per dish.")

    results = [normalize(raw, session) for raw in raws]
    return present_normalization(dish_name, results)
