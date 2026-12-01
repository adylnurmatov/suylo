from __future__ import annotations

from dataclasses import dataclass

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .errors import ApiError
from .models import ApiKey, User
from .ratelimit import limiter
from .security import decode_token, hash_api_key

bearer = HTTPBearer(auto_error=False)


@dataclass
class Caller:
    user: User | None = None
    api_key: ApiKey | None = None

    @property
    def rate_key(self) -> str:
        return f"user:{self.user.id}" if self.user else f"key:{self.api_key.id}"  # type: ignore[union-attr]


def _user_from_token(creds: HTTPAuthorizationCredentials | None, db: Session) -> User | None:
    if not creds:
        return None
    try:
        payload = decode_token(creds.credentials)
        uid = int(payload["sub"])
    except Exception:
        raise ApiError(401, "invalid_token", "Недействительный или просроченный токен")
    user = db.get(User, uid)
    if not user:
        raise ApiError(401, "invalid_token", "Пользователь не найден")
    return user


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    user = _user_from_token(creds, db)
    if not user:
        raise ApiError(401, "unauthorized", "Требуется вход", headers={"WWW-Authenticate": "Bearer"})
    return user


def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise ApiError(403, "forbidden", "Доступно только администратору")
    return user


def user_or_api_key(request: Request, creds: HTTPAuthorizationCredentials | None = Depends(bearer),
                    db: Session = Depends(get_db)) -> Caller:
    """JWT (students) or X-API-Key (external apps, A-10); applies rate limiting."""
    user = _user_from_token(creds, db)
    if user:
        caller, limit = Caller(user=user), get_settings().rate_limit_per_minute
    else:
        raw = request.headers.get("X-API-Key")
        if not raw:
            raise ApiError(401, "unauthorized", "Требуется вход или X-API-Key")
        key = db.scalar(select(ApiKey).where(ApiKey.key_hash == hash_api_key(raw), ApiKey.active.is_(True)))
        if not key:
            raise ApiError(401, "invalid_api_key", "Недействительный API-ключ")
        caller, limit = Caller(api_key=key), key.rate_limit
    ok, retry = limiter.hit(caller.rate_key, limit)
    if not ok:
        raise ApiError(429, "rate_limited", "Слишком много запросов, попробуйте позже",
                       {"retry_after": retry}, headers={"Retry-After": str(retry)})
    return caller
