"""Business logic: storing attempts, the error profile and exercise recommendation (A-6, A-7)."""

from __future__ import annotations

import random

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from suylo_ml.grammar.types import ERROR_TYPE_NAMES_RU

from .models import Attempt, AttemptError, Phrase, PhraseSet, User
from .storage import get_storage


def sound_errors(result: dict) -> list[AttemptError]:
    out = []
    for l in result.get("letters", []):
        if l.get("verdict") != "error":
            continue
        ch = l["char"].lower()
        said = l.get("likely_said")
        out.append(AttemptError(category="sound", code=f"{ch}→{said}" if said else ch, position=l["index"],
                                expected=ch, actual=said))
    return out


def grammar_errors(result: dict) -> list[AttemptError]:
    return [AttemptError(category="grammar", code=e["type"], position=e["start"], expected=e["suggestion"][:100],
                         actual=e["original"][:100]) for e in result.get("errors", [])]


def error_label(category: str, code: str) -> str:
    if category == "grammar":
        return ERROR_TYPE_NAMES_RU.get(code, code)
    if "→" in code:
        a, b = code.split("→", 1)
        return f"{a} → {b}"
    return f"звук «{code}»"


def error_profile(db: Session, user_id: int, limit: int = 10) -> list[dict]:
    rows = db.execute(
        select(AttemptError.category, AttemptError.code, func.count().label("n"),
               func.max(Attempt.created_at).label("last_seen"))
        .join(Attempt, Attempt.id == AttemptError.attempt_id)
        .where(Attempt.user_id == user_id)
        .group_by(AttemptError.category, AttemptError.code)
        .order_by(func.count().desc(), func.max(Attempt.created_at).desc())
        .limit(limit)
    ).all()
    return [{"category": c, "code": code, "count": n, "last_seen": ls, "label": error_label(c, code)}
            for c, code, n, ls in rows]


def next_exercises(db: Session, user: User, limit: int = 5, seed: int | None = None) -> list[tuple[Phrase, str]]:
    """Pick phrases that target the user's most frequent errors; fill up with not-yet-done phrases."""
    rng = random.Random(seed)
    profile = error_profile(db, user.id, limit=5)
    phrases = db.scalars(select(Phrase).join(PhraseSet)).all()
    recent = set(db.scalars(select(Attempt.phrase_id).where(Attempt.user_id == user.id)
                            .order_by(Attempt.created_at.desc()).limit(10)).all())
    done = set(db.scalars(select(Attempt.phrase_id).where(Attempt.user_id == user.id)).all())

    scored: list[tuple[float, Phrase, str]] = []
    for p in phrases:
        kind = p.set.type
        score = 0.0
        for rank, item in enumerate(profile):
            w = (len(profile) - rank) * item["count"]
            if item["category"] == "sound" and kind == "speaking":
                target = item["code"].split("→")[0]
                if target in (p.target_sounds or []) or target in p.text_ky.lower():
                    score += w * (2 if target in (p.target_sounds or []) else 1)
            if item["category"] == "grammar" and kind == "writing" and item["code"] in (p.target_grammar or []):
                score += w * 2
        if p.id in recent:
            score *= 0.2
        if p.id not in done:
            score += 0.5
        score += rng.random() * 0.1
        scored.append((score, p, kind))
    scored.sort(key=lambda t: t[0], reverse=True)
    return [(p, kind) for _, p, kind in scored[:limit]]


def delete_user_data(db: Session, user: User) -> int:
    storage = get_storage()
    attempts = db.scalars(select(Attempt).where(Attempt.user_id == user.id)).all()
    for a in attempts:
        if a.audio_key:
            try:
                storage.delete(a.audio_key)
            except Exception:
                pass
        db.delete(a)
    db.commit()
    return len(attempts)
