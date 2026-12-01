from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import current_user
from ..models import Attempt, User
from ..schemas import ErrorProfileItem, ErrorProfileOut, UserOut, UserUpdate
from ..services import delete_user_data, error_profile

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user


@router.patch("/me", response_model=UserOut)
def update_me(body: UserUpdate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(user, k, v)
    db.commit()
    db.refresh(user)
    return user


@router.delete("/me/data")
def delete_my_data(delete_account: bool = Query(False), user: User = Depends(current_user),
                   db: Session = Depends(get_db)):
    """A-11: delete all attempts and voice recordings; optionally the account itself."""
    n = delete_user_data(db, user)
    if delete_account:
        db.delete(user)
        db.commit()
    return {"deleted_attempts": n, "account_deleted": delete_account}


@router.get("/me/error-profile", response_model=ErrorProfileOut)
def my_error_profile(limit: int = Query(10, ge=1, le=50), user: User = Depends(current_user),
                     db: Session = Depends(get_db)):
    counts = dict(db.execute(select(Attempt.kind, func.count()).where(Attempt.user_id == user.id)
                             .group_by(Attempt.kind)).all())
    avg = db.scalar(select(func.avg(Attempt.overall_score))
                    .where(Attempt.user_id == user.id, Attempt.kind == "speaking"))
    return ErrorProfileOut(
        total_attempts=sum(counts.values()), speaking_attempts=counts.get("speaking", 0),
        writing_attempts=counts.get("writing", 0), avg_speaking_score=round(avg, 1) if avg is not None else None,
        items=[ErrorProfileItem(**i) for i in error_profile(db, user.id, limit)],
    )
