"""Controller for the ingredient catalog (used by the review picker)."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import catalog
from app.views.review import AllergenGroupOut, IngredientOut, present_group, present_ingredient

router = APIRouter(prefix="/api", tags=["catalog"])


@router.get("/ingredients", response_model=list[IngredientOut])
def search_ingredients(
    q: str = Query("", max_length=100),
    limit: int = Query(20, ge=1, le=100),
    session: Session = Depends(get_session),
):
    return [present_ingredient(c) for c in catalog.search_ingredients(session, q, limit)]


@router.get("/allergen-groups", response_model=list[AllergenGroupOut])
def allergen_groups(session: Session = Depends(get_session)):
    return [present_group(g) for g in catalog.list_allergen_groups(session)]
