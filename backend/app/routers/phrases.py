from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy import distinct, func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import current_user
from ..errors import ApiError
from ..models import Attempt, Phrase, PhraseSet, User
from ..schemas import PhraseOut, PhraseSetOut
from ..storage import get_storage

router = APIRouter(tags=["phrases"])


def phrase_out(p: Phrase) -> PhraseOut:
    out = PhraseOut.model_validate(p)
    out.kind = p.set.type if p.set else None
    if p.reference_audio_key:
        out.reference_audio_url = get_storage().url(p.reference_audio_key) or f"/api/v1/phrases/{p.id}/reference-audio"
    return out


@router.get("/phrase-sets", response_model=list[PhraseSetOut])
def list_sets(type: str | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = select(PhraseSet).order_by(PhraseSet.level, PhraseSet.id)
    if type:
        q = q.where(PhraseSet.type == type)
    sets = db.scalars(q).all()
    counts = dict(db.execute(select(Phrase.set_id, func.count()).group_by(Phrase.set_id)).all())
    done = dict(db.execute(
        select(Phrase.set_id, func.count(distinct(Attempt.phrase_id)))
        .join(Attempt, Attempt.phrase_id == Phrase.id).where(Attempt.user_id == user.id)
        .group_by(Phrase.set_id)).all())
    out = []
    for s in sets:
        o = PhraseSetOut.model_validate(s)
        o.phrase_count, o.done_count = counts.get(s.id, 0), done.get(s.id, 0)
        out.append(o)
    return out


@router.get("/phrase-sets/{set_id}/phrases", response_model=list[PhraseOut])
def set_phrases(set_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = db.get(PhraseSet, set_id)
    if not s:
        raise ApiError(404, "not_found", "Набор не найден")
    return [phrase_out(p) for p in s.phrases]


@router.get("/phrases/{phrase_id}", response_model=PhraseOut)
def get_phrase(phrase_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.get(Phrase, phrase_id)
    if not p:
        raise ApiError(404, "not_found", "Фраза не найдена")
    return phrase_out(p)


@router.get("/phrases/{phrase_id}/reference-audio")
def reference_audio(phrase_id: int, db: Session = Depends(get_db)):
    """Public: reference audio is course content (no personal data); <audio> tags can't send JWT."""
    p = db.get(Phrase, phrase_id)
    if not p or not p.reference_audio_key:
        raise ApiError(404, "not_found", "Эталонное аудио отсутствует")
    try:
        data = get_storage().open(p.reference_audio_key)
    except FileNotFoundError:
        raise ApiError(404, "not_found", "Файл эталонного аудио не найден")
    media = "audio/wav" if p.reference_audio_key.endswith(".wav") else "audio/mpeg"
    return Response(content=data, media_type=media, headers={"Cache-Control": "public, max-age=86400"})
