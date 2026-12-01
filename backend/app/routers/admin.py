"""Admin section API (A-9) and API keys (A-10)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from suylo_ml.errors import AudioError
from suylo_ml.pronunciation.audio import decode, to_wav_bytes

from ..db import get_db
from ..deps import require_admin
from ..errors import ApiError
from ..models import ApiKey, Attempt, AttemptError, Phrase, PhraseSet, User
from ..schemas import ApiKeyIn, ApiKeyOut, PhraseIn, PhraseOut, PhraseSetIn, PhraseSetOut, PhraseUpdate
from ..security import generate_api_key
from ..services import error_label
from ..storage import get_storage, reference_audio_key
from .phrases import phrase_out

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


# ---------- phrase sets
@router.post("/phrase-sets", response_model=PhraseSetOut, status_code=201)
def create_set(body: PhraseSetIn, db: Session = Depends(get_db)):
    s = PhraseSet(**body.model_dump())
    db.add(s)
    db.commit()
    db.refresh(s)
    return s


@router.put("/phrase-sets/{set_id}", response_model=PhraseSetOut)
def update_set(set_id: int, body: PhraseSetIn, db: Session = Depends(get_db)):
    s = db.get(PhraseSet, set_id)
    if not s:
        raise ApiError(404, "not_found", "Набор не найден")
    for k, v in body.model_dump().items():
        setattr(s, k, v)
    db.commit()
    return s


@router.delete("/phrase-sets/{set_id}", status_code=204)
def delete_set(set_id: int, db: Session = Depends(get_db)):
    s = db.get(PhraseSet, set_id)
    if not s:
        raise ApiError(404, "not_found", "Набор не найден")
    keys = [p.reference_audio_key for p in s.phrases if p.reference_audio_key]
    db.delete(s)
    db.commit()
    for k in keys:
        get_storage().delete(k)


# ---------- phrases
@router.post("/phrases", response_model=PhraseOut, status_code=201)
def create_phrase(body: PhraseIn, db: Session = Depends(get_db)):
    if not db.get(PhraseSet, body.set_id):
        raise ApiError(404, "not_found", "Набор не найден")
    p = Phrase(**body.model_dump())
    db.add(p)
    db.commit()
    db.refresh(p)
    return phrase_out(p)


@router.put("/phrases/{phrase_id}", response_model=PhraseOut)
def update_phrase(phrase_id: int, body: PhraseUpdate, db: Session = Depends(get_db)):
    p = db.get(Phrase, phrase_id)
    if not p:
        raise ApiError(404, "not_found", "Фраза не найдена")
    data = body.model_dump(exclude_unset=True)
    if "set_id" in data and not db.get(PhraseSet, data["set_id"]):
        raise ApiError(404, "not_found", "Набор не найден")
    for k, v in data.items():
        setattr(p, k, v)
    db.commit()
    db.refresh(p)
    return phrase_out(p)


@router.delete("/phrases/{phrase_id}", status_code=204)
def delete_phrase(phrase_id: int, db: Session = Depends(get_db)):
    p = db.get(Phrase, phrase_id)
    if not p:
        raise ApiError(404, "not_found", "Фраза не найдена")
    key = p.reference_audio_key
    db.delete(p)
    db.commit()
    if key:
        get_storage().delete(key)


@router.post("/phrases/{phrase_id}/reference-audio", response_model=PhraseOut)
def upload_reference(phrase_id: int, audio: UploadFile = File(...), db: Session = Depends(get_db)):
    p = db.get(Phrase, phrase_id)
    if not p:
        raise ApiError(404, "not_found", "Фраза не найдена")
    data = audio.file.read(10 * 1024 * 1024 + 1)
    try:
        samples = decode(data)
    except AudioError as e:
        raise ApiError(422, e.code, e.message)
    p.reference_audio_key = get_storage().save(reference_audio_key(p.id), to_wav_bytes(samples), "audio/wav")
    db.commit()
    db.refresh(p)
    return phrase_out(p)


@router.delete("/phrases/{phrase_id}/reference-audio", response_model=PhraseOut)
def delete_reference(phrase_id: int, db: Session = Depends(get_db)):
    p = db.get(Phrase, phrase_id)
    if not p:
        raise ApiError(404, "not_found", "Фраза не найдена")
    if p.reference_audio_key:
        get_storage().delete(p.reference_audio_key)
        p.reference_audio_key = None
        db.commit()
    return phrase_out(p)


# ---------- stats
@router.get("/stats")
def stats(db: Session = Depends(get_db)):
    by_kind = dict(db.execute(select(Attempt.kind, func.count()).group_by(Attempt.kind)).all())
    avg = dict(db.execute(select(Attempt.kind, func.avg(Attempt.overall_score)).group_by(Attempt.kind)).all())
    top = db.execute(select(AttemptError.category, AttemptError.code, func.count().label("n"))
                     .group_by(AttemptError.category, AttemptError.code)
                     .order_by(func.count().desc()).limit(20)).all()
    latencies = {}
    for kind in ("speaking", "writing"):
        vals = sorted(db.scalars(select(Attempt.latency_ms).where(Attempt.kind == kind)
                                 .order_by(Attempt.created_at.desc()).limit(1000)).all())
        if vals:
            latencies[kind] = {"p50": vals[len(vals) // 2], "p95": vals[min(len(vals) - 1, int(len(vals) * 0.95))]}
    hardest = db.execute(
        select(Phrase.id, Phrase.text_ky, func.avg(Attempt.overall_score).label("avg"), func.count().label("n"))
        .join(Attempt, Attempt.phrase_id == Phrase.id).where(Attempt.kind == "speaking")
        .group_by(Phrase.id, Phrase.text_ky).having(func.count() >= 3)
        .order_by(func.avg(Attempt.overall_score)).limit(10)).all()
    return {
        "users": db.scalar(select(func.count()).select_from(User)),
        "attempts": {"speaking": by_kind.get("speaking", 0), "writing": by_kind.get("writing", 0)},
        "avg_score": {k: round(v, 1) if v is not None else None for k, v in avg.items()},
        "top_errors": [{"category": c, "code": code, "label": error_label(c, code), "count": n} for c, code, n in top],
        "latency_ms": latencies,
        "hardest_phrases": [{"id": i, "text": t, "avg_score": round(a, 1), "attempts": n} for i, t, a, n in hardest],
        "phrase_sets": db.scalar(select(func.count()).select_from(PhraseSet)),
        "phrases": db.scalar(select(func.count()).select_from(Phrase)),
    }


# ---------- API keys
@router.get("/api-keys", response_model=list[ApiKeyOut])
def list_keys(db: Session = Depends(get_db)):
    return db.scalars(select(ApiKey).order_by(ApiKey.id)).all()


@router.post("/api-keys", response_model=ApiKeyOut, status_code=201)
def create_key(body: ApiKeyIn, db: Session = Depends(get_db)):
    raw, prefix, h = generate_api_key()
    k = ApiKey(owner=body.owner, key_prefix=prefix, key_hash=h, rate_limit=body.rate_limit)
    db.add(k)
    db.commit()
    db.refresh(k)
    out = ApiKeyOut.model_validate(k)
    out.key = raw
    return out


@router.delete("/api-keys/{key_id}", status_code=204)
def revoke_key(key_id: int, db: Session = Depends(get_db)):
    k = db.get(ApiKey, key_id)
    if not k:
        raise ApiError(404, "not_found", "Ключ не найден")
    k.active = False
    db.commit()
