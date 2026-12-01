"""Data model (section 10)."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text,
                        UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(16), default="student")  # student | admin
    native_language: Mapped[str] = mapped_column(String(8), default="ru")
    ui_language: Mapped[str] = mapped_column(String(8), default="ru")
    consent_voice: Mapped[bool] = mapped_column(Boolean, default=False)
    consent_research: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    attempts: Mapped[list[Attempt]] = relationship(back_populates="user", cascade="all, delete-orphan")


class PhraseSet(Base):
    __tablename__ = "phrase_sets"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    type: Mapped[str] = mapped_column(String(16))  # speaking | writing
    level: Mapped[str] = mapped_column(String(8), default="A1")
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    phrases: Mapped[list[Phrase]] = relationship(back_populates="set", cascade="all, delete-orphan",
                                                 order_by="Phrase.id")


class Phrase(Base):
    __tablename__ = "phrases"

    id: Mapped[int] = mapped_column(primary_key=True)
    set_id: Mapped[int] = mapped_column(ForeignKey("phrase_sets.id", ondelete="CASCADE"), index=True)
    text_ky: Mapped[str] = mapped_column(String(300))
    translation_ru: Mapped[str | None] = mapped_column(String(300), nullable=True)
    target_sounds: Mapped[list] = mapped_column(JSON, default=list)
    target_grammar: Mapped[list] = mapped_column(JSON, default=list)
    reference_audio_key: Mapped[str | None] = mapped_column(String(300), nullable=True)
    prompt: Mapped[str | None] = mapped_column(Text, nullable=True)  # task for writing exercises

    set: Mapped[PhraseSet] = relationship(back_populates="phrases")


class Attempt(Base):
    __tablename__ = "attempts"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    phrase_id: Mapped[int | None] = mapped_column(ForeignKey("phrases.id", ondelete="SET NULL"), nullable=True,
                                                  index=True)
    kind: Mapped[str] = mapped_column(String(16))  # speaking | writing
    audio_key: Mapped[str | None] = mapped_column(String(300), nullable=True)
    input_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    overall_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    result_json: Mapped[dict] = mapped_column(JSON, default=dict)
    model_version: Mapped[str] = mapped_column(String(200))
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    user: Mapped[User] = relationship(back_populates="attempts")
    phrase: Mapped[Phrase | None] = relationship()
    errors: Mapped[list[AttemptError]] = relationship(back_populates="attempt", cascade="all, delete-orphan")


class AttemptError(Base):
    __tablename__ = "attempt_errors"

    id: Mapped[int] = mapped_column(primary_key=True)
    attempt_id: Mapped[int] = mapped_column(ForeignKey("attempts.id", ondelete="CASCADE"), index=True)
    category: Mapped[str] = mapped_column(String(16))  # sound | grammar
    code: Mapped[str] = mapped_column(String(64), index=True)  # e.g. "ө→о", "vowel_harmony"
    position: Mapped[int | None] = mapped_column(Integer, nullable=True)
    expected: Mapped[str | None] = mapped_column(String(100), nullable=True)
    actual: Mapped[str | None] = mapped_column(String(100), nullable=True)

    attempt: Mapped[Attempt] = relationship(back_populates="errors")


class ApiKey(Base):
    __tablename__ = "api_keys"

    id: Mapped[int] = mapped_column(primary_key=True)
    owner: Mapped[str] = mapped_column(String(200))
    key_prefix: Mapped[str] = mapped_column(String(16), index=True)
    key_hash: Mapped[str] = mapped_column(String(128), unique=True)
    rate_limit: Mapped[int] = mapped_column(Integer, default=60)  # requests per minute
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ModelVersion(Base):
    __tablename__ = "model_versions"
    __table_args__ = (UniqueConstraint("module", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    module: Mapped[str] = mapped_column(String(32))  # pronunciation | grammar
    name: Mapped[str] = mapped_column(String(200))
    metrics_json: Mapped[dict] = mapped_column(JSON, default=dict)
    deployed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
