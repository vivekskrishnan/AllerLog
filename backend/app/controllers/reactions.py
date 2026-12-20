"""Controller for reactions and the symptom list."""
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import reaction_logging
from app.views.reaction import ReactionCreate, ReactionOut, SymptomOut, present_reaction, present_symptom

router = APIRouter(prefix="/api", tags=["reactions"])


@router.post("/reactions", response_model=ReactionOut, status_code=201)
def create_reaction(body: ReactionCreate, session: Session = Depends(get_session)):
    reaction = reaction_logging.create_reaction(
        session, body.symptom_ids, body.severity, body.occurred_at, body.notes
    )
    return present_reaction(reaction)


@router.get("/reactions", response_model=list[ReactionOut])
def list_reactions(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_session),
):
    return [present_reaction(r) for r in reaction_logging.list_reactions(session, limit, offset)]


@router.delete("/reactions/{reaction_id}", status_code=204)
def delete_reaction(reaction_id: int, session: Session = Depends(get_session)):
    if not reaction_logging.delete_reaction(session, reaction_id):
        raise HTTPException(404, "Reaction not found.")
    return Response(status_code=204)


@router.get("/symptoms", response_model=list[SymptomOut])
def list_symptoms(session: Session = Depends(get_session)):
    return [present_symptom(s) for s in reaction_logging.list_symptoms(session)]
