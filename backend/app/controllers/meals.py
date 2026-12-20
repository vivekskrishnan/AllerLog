"""Controller for meals: translate HTTP to model calls and model errors to HTTP errors."""
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import meal_logging
from app.views.meal import MealCreate, MealOut, present_meal

router = APIRouter(prefix="/api/meals", tags=["meals"])


@router.post("", response_model=MealOut, status_code=201)
def create_meal(body: MealCreate, session: Session = Depends(get_session)):
    meal = meal_logging.create_meal(session, body.dish_name, body.ingredients, body.eaten_at)
    return present_meal(meal)


@router.get("", response_model=list[MealOut])
def list_meals(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_session),
):
    return [present_meal(m) for m in meal_logging.list_meals(session, limit, offset)]


@router.delete("/{meal_id}", status_code=204)
def delete_meal(meal_id: int, session: Session = Depends(get_session)):
    if not meal_logging.delete_meal(session, meal_id):
        raise HTTPException(404, "Meal not found.")
    return Response(status_code=204)
