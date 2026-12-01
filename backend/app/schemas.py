from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- auth / users
class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    ui_language: Literal["ru", "ky"] = "ru"
    native_language: str = Field(default="ru", max_length=8)
    consent_voice: bool = False
    consent_research: bool = False


class LoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=255)  # not EmailStr: bootstrap admin may use a .local domain
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: "UserOut"


class UserOut(ORM):
    id: int
    email: str
    role: str
    native_language: str
    ui_language: str
    consent_voice: bool
    consent_research: bool
    created_at: datetime


class UserUpdate(BaseModel):
    ui_language: Literal["ru", "ky"] | None = None
    native_language: str | None = Field(default=None, max_length=8)
    consent_voice: bool | None = None
    consent_research: bool | None = None


# ---------- phrases
class PhraseSetIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    type: Literal["speaking", "writing"]
    level: str = Field(default="A1", max_length=8)
    description: str | None = None


class PhraseSetOut(ORM):
    id: int
    title: str
    type: str
    level: str
    description: str | None
    phrase_count: int = 0
    done_count: int = 0


class PhraseIn(BaseModel):
    set_id: int
    text_ky: str = Field(min_length=1, max_length=300)
    translation_ru: str | None = Field(default=None, max_length=300)
    target_sounds: list[str] = []
    target_grammar: list[str] = []
    prompt: str | None = None


class PhraseUpdate(BaseModel):
    text_ky: str | None = Field(default=None, min_length=1, max_length=300)
    translation_ru: str | None = None
    target_sounds: list[str] | None = None
    target_grammar: list[str] | None = None
    prompt: str | None = None
    set_id: int | None = None


class PhraseOut(ORM):
    id: int
    set_id: int
    text_ky: str
    translation_ru: str | None
    target_sounds: list[str]
    target_grammar: list[str]
    prompt: str | None
    reference_audio_url: str | None = None
    kind: str | None = None


# ---------- grammar
class GrammarIn(BaseModel):
    text: str = Field(min_length=1, max_length=300)
    mode: Literal["rules", "neural", "hybrid"] = "hybrid"
    phrase_id: int | None = None


# ---------- attempts / profile
class AttemptOut(ORM):
    id: int
    phrase_id: int | None
    kind: str
    input_text: str | None
    overall_score: float | None
    model_version: str
    latency_ms: int
    created_at: datetime
    has_audio: bool = False
    phrase_text: str | None = None
    error_count: int = 0
    result_json: dict | None = None


class AttemptPage(BaseModel):
    items: list[AttemptOut]
    total: int


class ErrorProfileItem(BaseModel):
    category: str
    code: str
    count: int
    last_seen: datetime
    label: str


class ErrorProfileOut(BaseModel):
    total_attempts: int
    speaking_attempts: int
    writing_attempts: int
    avg_speaking_score: float | None
    items: list[ErrorProfileItem]


# ---------- admin
class ApiKeyIn(BaseModel):
    owner: str = Field(min_length=1, max_length=200)
    rate_limit: int = Field(default=60, ge=1, le=10_000)


class ApiKeyOut(ORM):
    id: int
    owner: str
    key_prefix: str
    rate_limit: int
    active: bool
    created_at: datetime
    key: str | None = None  # returned only once at creation


TokenOut.model_rebuild()
