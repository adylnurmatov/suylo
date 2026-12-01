from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..errors import ApiError
from ..models import User
from ..ratelimit import limiter
from ..schemas import LoginIn, RegisterIn, TokenOut, UserOut
from ..security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


def _limit_ip(request: Request, scope: str, limit: int = 20) -> None:
    ip = request.client.host if request.client else "unknown"
    ok, retry = limiter.hit(f"{scope}:{ip}", limit)
    if not ok:
        raise ApiError(429, "rate_limited", "Слишком много попыток, попробуйте позже", {"retry_after": retry},
                       headers={"Retry-After": str(retry)})


def _token(user: User) -> TokenOut:
    token, exp = create_access_token(user.id, user.role)
    return TokenOut(access_token=token, expires_in=exp, user=UserOut.model_validate(user))


@router.post("/register", response_model=TokenOut, status_code=201)
def register(body: RegisterIn, request: Request, db: Session = Depends(get_db)):
    _limit_ip(request, "register")
    email = body.email.lower()
    if db.scalar(select(func.count()).select_from(User).where(User.email == email)):
        raise ApiError(409, "email_taken", "Пользователь с таким e-mail уже зарегистрирован")
    user = User(email=email, password_hash=hash_password(body.password), ui_language=body.ui_language,
                native_language=body.native_language, consent_voice=body.consent_voice,
                consent_research=body.consent_research)
    db.add(user)
    db.commit()
    db.refresh(user)
    return _token(user)


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    _limit_ip(request, "login")
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if not user or not verify_password(body.password, user.password_hash):
        raise ApiError(401, "invalid_credentials", "Неверный e-mail или пароль")
    return _token(user)
