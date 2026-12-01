"""POST /pronunciation/assess and POST /grammar/check (both: student JWT or X-API-Key)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from suylo_ml.pronunciation.audio import decode, to_wav_bytes

from ..config import get_settings
from ..db import get_db
from ..deps import Caller, user_or_api_key
from ..errors import ApiError
from ..ml import registry
from ..models import Attempt, Phrase
from ..schemas import GrammarIn
from ..services import grammar_errors, sound_errors
from ..storage import attempt_audio_key, get_storage

router = APIRouter(tags=["assessment"])


@router.post("/pronunciation/assess")
def assess_pronunciation(
    audio: UploadFile = File(..., description="WebM/Opus, Ogg, MP4/AAC or WAV, up to 10 s"),
    phrase_id: int | None = Form(None),
    text: str | None = Form(None, max_length=300),
    caller: Caller = Depends(user_or_api_key),
    db: Session = Depends(get_db),
):
    phrase = None
    if phrase_id is not None:
        phrase = db.get(Phrase, phrase_id)
        if not phrase:
            raise ApiError(404, "not_found", "Фраза не найдена")
        text = phrase.text_ky
    if not text:
        raise ApiError(422, "text_required", "Нужно передать phrase_id или text")

    max_bytes = get_settings().max_audio_bytes
    data = audio.file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ApiError(413, "audio_too_large", "Файл слишком большой")

    samples = decode(data)  # raises AudioError (P-5) → 422 in uniform format
    assessor = registry.get_assessor()
    result = assessor.assess(samples, text, target_sounds=phrase.target_sounds if phrase else None).to_dict()

    if caller.user:
        user = caller.user
        attempt = Attempt(user_id=user.id, phrase_id=phrase.id if phrase else None, kind="speaking",
                          input_text=text, overall_score=result["overall_score"] if result["status"] == "ok" else None,
                          result_json=result, model_version=result["model_version"], latency_ms=result["latency_ms"])
        attempt.errors = sound_errors(result)
        db.add(attempt)
        db.flush()
        if user.consent_voice:  # A-11: store voice only with consent
            attempt.audio_key = get_storage().save(attempt_audio_key(user.id, attempt.id), to_wav_bytes(samples),
                                                   "audio/wav")
        db.commit()
        result["attempt_id"] = attempt.id
    return result


@router.post("/grammar/check")
def check_grammar(body: GrammarIn, caller: Caller = Depends(user_or_api_key), db: Session = Depends(get_db)):
    phrase = None
    if body.phrase_id is not None:
        phrase = db.get(Phrase, body.phrase_id)
        if not phrase:
            raise ApiError(404, "not_found", "Задание не найдено")
    result = registry.get_grammar().check(body.text, body.mode)
    if phrase is not None:
        # reference answer for writing tasks: show it when the learner's (corrected) answer differs
        norm = lambda s: " ".join(s.lower().replace("ё", "е").strip(" .!?").split())  # noqa: E731
        result["reference_answer"] = phrase.text_ky
        result["matches_reference"] = norm(result["corrected"]) == norm(phrase.text_ky)
    if caller.user:
        n = len(result["errors"])
        attempt = Attempt(user_id=caller.user.id, phrase_id=phrase.id if phrase else None, kind="writing",
                          input_text=body.text, overall_score=max(0, 100 - 25 * n), result_json=result,
                          model_version=result["model_version"], latency_ms=result["latency_ms"])
        attempt.errors = grammar_errors(result)
        db.add(attempt)
        db.commit()
        result["attempt_id"] = attempt.id
    return result
