"""Bootstrap: admin user from env + demo phrase sets (idempotent).

    python -m app.seed
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import get_settings
from .db import SessionLocal
from .models import Phrase, PhraseSet, User
from .security import hash_password

log = logging.getLogger("suylo.seed")
SEED_FILE = Path(__file__).with_name("seed_data.json")


def seed_admin(db: Session) -> None:
    s = get_settings()
    if not s.admin_email or not s.admin_password:
        return
    user = db.scalar(select(User).where(User.email == s.admin_email.lower()))
    if user is None:
        db.add(User(email=s.admin_email.lower(), password_hash=hash_password(s.admin_password), role="admin"))
        log.info("admin %s created", s.admin_email)
    elif user.role != "admin":
        user.role = "admin"
    db.commit()


def seed_content(db: Session, path: Path = SEED_FILE) -> int:
    if db.scalar(select(func.count()).select_from(PhraseSet)):
        return 0
    data = json.loads(path.read_text(encoding="utf-8"))
    n = 0
    for s in data["sets"]:
        ps = PhraseSet(title=s["title"], type=s["type"], level=s["level"], description=s.get("description"))
        for p in s["phrases"]:
            ps.phrases.append(Phrase(text_ky=p["text_ky"], translation_ru=p.get("translation_ru"),
                                     target_sounds=p.get("target_sounds", []),
                                     target_grammar=p.get("target_grammar", []), prompt=p.get("prompt")))
            n += 1
        db.add(ps)
    db.commit()
    return n


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    with SessionLocal() as db:
        seed_admin(db)
        if get_settings().seed_demo_content:
            n = seed_content(db)
            log.info("seeded %d phrases", n)


if __name__ == "__main__":
    main()
