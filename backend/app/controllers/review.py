"""Controller for the review queue."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import review
from app.models.catalog import NewIngredient
from app.views.review import (
    ConfirmOut, ConfirmRequest, ReviewItemOut, present_confirm, present_review_item,
)

router = APIRouter(prefix="/api/review", tags=["review"])


@router.get("", response_model=list[ReviewItemOut])
def list_pending(session: Session = Depends(get_session)):
    return [present_review_item(i) for i in review.list_pending(session)]


@router.post("/{item_id}/confirm", response_model=ConfirmOut)
def confirm(item_id: int, body: ConfirmRequest, session: Session = Depends(get_session)):
    new = NewIngredient(**body.new_ingredient.model_dump()) if body.new_ingredient else None
    outcome = review.confirm_item(session, item_id, body.canonical_id, new)
    return present_confirm(outcome)


@router.post("/{item_id}/reject", response_model=ReviewItemOut)
def reject(item_id: int, session: Session = Depends(get_session)):
    item = review.reject_suggestion(session, item_id)
    return present_review_item(item)
