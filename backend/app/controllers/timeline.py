"""Controller for the timeline: meals and reactions in one time-ordered list."""
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import timeline
from app.views.timeline import TimelineEntryOut, present_entry

router = APIRouter(prefix="/api/timeline", tags=["timeline"])


@router.get("", response_model=list[TimelineEntryOut])
def get_timeline(
    start: datetime | None = None,
    end: datetime | None = None,
    limit: int = Query(200, ge=1, le=timeline.MAX_LIMIT),
    session: Session = Depends(get_session),
):
    return [present_entry(e) for e in timeline.build_timeline(session, start, end, limit)]
