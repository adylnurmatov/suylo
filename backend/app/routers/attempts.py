from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ..db import get_db
from ..deps import current_user
from ..errors import ApiError
from ..models import Attempt, User
from ..schemas import AttemptOut, AttemptPage, PhraseOut
from ..services import next_exercises
from ..storage import get_storage
from .phrases import phrase_out

router = APIRouter(tags=["attempts"])


def attempt_out(a: Attempt, full: bool = False) -> AttemptOut:
    o = AttemptOut.model_validate(a)
    o.has_audio = bool(a.audio_key)
    o.phrase_text = a.phrase.text_ky if a.phrase else a.input_text
    o.error_count = len(a.errors)
    if not full:
        o.result_json = None
    return o


@router.get("/attempts", response_model=AttemptPage)
def list_attempts(
    kind: str | None = Query(None, pattern="^(speaking|writing)$"),
    phrase_id: int | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    q = select(Attempt).where(Attempt.user_id == user.id)
    if kind:
        q = q.where(Attempt.kind == kind)
    if phrase_id:
        q = q.where(Attempt.phrase_id == phrase_id)
    if date_from:
        q = q.where(Attempt.created_at >= date_from)
    if date_to:
        q = q.where(Attempt.created_at <= date_to)
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    items = db.scalars(q.options(selectinload(Attempt.errors), selectinload(Attempt.phrase))
                       .order_by(Attempt.created_at.desc(), Attempt.id.desc()).limit(limit).offset(offset)).all()
    return AttemptPage(items=[attempt_out(a) for a in items], total=total or 0)


def _own_attempt(db: Session, user: User, attempt_id: int) -> Attempt:
    a = db.get(Attempt, attempt_id)
    if not a or a.user_id != user.id:
        raise ApiError(404, "not_found", "Попытка не найдена")
    return a


@router.get("/attempts/{attempt_id}", response_model=AttemptOut)
def get_attempt(attempt_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return attempt_out(_own_attempt(db, user, attempt_id), full=True)


@router.get("/attempts/{attempt_id}/audio")
def attempt_audio(attempt_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    a = _own_attempt(db, user, attempt_id)
    if not a.audio_key:
        raise ApiError(404, "not_found", "Запись не сохранена")
    return Response(get_storage().open(a.audio_key), media_type="audio/wav")


@router.get("/exercises/next", response_model=list[PhraseOut])
def exercises_next(limit: int = Query(5, ge=1, le=20), user: User = Depends(current_user),
                   db: Session = Depends(get_db)):
    """A-7: phrases targeting the most frequent errors of the user."""
    return [phrase_out(p) for p, _ in next_exercises(db, user, limit)]
