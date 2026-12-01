import os
import sys
from pathlib import Path

import pytest

os.environ.update({
    "DATABASE_URL": "sqlite://",
    "PRON_BACKEND": "mock",
    "LOAD_MODELS_ON_STARTUP": "false",
    "JWT_SECRET": "test-secret-0123456789abcdef0123456789",
    "CALIBRATION_PATH": "",
    "RATE_LIMIT_PER_MINUTE": "1000",
})
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import models  # noqa: E402,F401
from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.ratelimit import limiter  # noqa: E402
from app.seed import seed_content  # noqa: E402
from app.security import hash_password  # noqa: E402
from app.storage import LocalStorage, set_storage  # noqa: E402
from suylo_ml.pronunciation.audio import to_wav_bytes  # noqa: E402


@pytest.fixture(autouse=True)
def _db(tmp_path):
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    set_storage(LocalStorage(tmp_path / "audio"))
    limiter.reset()
    with SessionLocal() as db:
        seed_content(db)
        db.add(models.User(email="admin@suylo.kg", password_hash=hash_password("adminpass1"), role="admin"))
        db.commit()
    yield
    set_storage(None)


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def _auth(client, email, password, register=True, **extra):
    if register:
        r = client.post("/api/v1/auth/register", json={"email": email, "password": password, **extra})
        assert r.status_code == 201, r.text
        token = r.json()["access_token"]
    else:
        r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
        assert r.status_code == 200, r.text
        token = r.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def student(client):
    return _auth(client, "learner@example.com", "password123", consent_voice=True)


@pytest.fixture
def admin(client):
    return _auth(client, "admin@suylo.kg", "adminpass1", register=False)


@pytest.fixture
def speech_wav():
    sr = 16_000
    n = int(2.0 * sr)
    t = np.arange(n) / sr
    env = np.zeros(n)
    env[int(0.2 * sr): n - int(0.2 * sr)] = 1
    rng = np.random.default_rng(0)
    x = 0.3 * env * (np.sin(2 * np.pi * 180 * t) + 0.5 * np.sin(2 * np.pi * 900 * t)) + 0.003 * rng.normal(size=n)
    return to_wav_bytes(x.astype(np.float32))
