"""Controller: validates the request, calls the model, hands the result to the view.
Preview only; nothing is saved (see controllers/meals.py for saving)."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_session
from app.models.meal_logging import clean_dish_name, parse_ingredient_list
from app.models.normalizer import normalize
from app.views.normalize import NormalizeRequest, NormalizeResponse, present_normalization

router = APIRouter(prefix="/api", tags=["normalize"])


@router.post("/normalize", response_model=NormalizeResponse)
def normalize_ingredients(body: NormalizeRequest, session: Session = Depends(get_session)):
    dish_name = clean_dish_name(body.dish_name)
    raws = parse_ingredient_list(body.ingredients)
    return present_normalization(dish_name, [normalize(raw, session, use_llm=True) for raw in raws])
