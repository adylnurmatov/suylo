import numpy as np

from suylo_ml.pronunciation.audio import to_wav_bytes

API = "/api/v1"


def _err(r, status, code=None):
    assert r.status_code == status, r.text
    body = r.json()
    assert set(body) == {"error"} and {"code", "message", "details"} <= set(body["error"])
    if code:
        assert body["error"]["code"] == code, body


# ---------------- auth
def test_register_login_me(client):
    r = client.post(f"{API}/auth/register", json={"email": "A@b.com", "password": "password123", "ui_language": "ky"})
    assert r.status_code == 201
    assert r.json()["user"]["email"] == "a@b.com"
    _err(client.post(f"{API}/auth/register", json={"email": "a@b.com", "password": "password123"}), 409, "email_taken")
    _err(client.post(f"{API}/auth/login", json={"email": "a@b.com", "password": "wrongpass1"}), 401,
         "invalid_credentials")
    tok = client.post(f"{API}/auth/login", json={"email": "a@b.com", "password": "password123"}).json()["access_token"]
    me = client.get(f"{API}/users/me", headers={"Authorization": f"Bearer {tok}"}).json()
    assert me["ui_language"] == "ky" and me["role"] == "student"


def test_validation_and_auth_errors_are_uniform(client):
    _err(client.post(f"{API}/auth/register", json={"email": "bad", "password": "1"}), 422, "validation_error")
    _err(client.get(f"{API}/users/me"), 401, "unauthorized")
    _err(client.get(f"{API}/users/me", headers={"Authorization": "Bearer garbage"}), 401, "invalid_token")
    _err(client.get(f"{API}/nope"), 404)


def test_update_consent(client, student):
    r = client.patch(f"{API}/users/me", headers=student, json={"consent_voice": False})
    assert r.json()["consent_voice"] is False


# ---------------- phrases
def test_phrase_sets(client, student):
    sets = client.get(f"{API}/phrase-sets", headers=student).json()
    assert len(sets) == 5 and all(s["phrase_count"] > 0 for s in sets)
    sp = [s for s in sets if s["type"] == "speaking"][0]
    phrases = client.get(f"{API}/phrase-sets/{sp['id']}/phrases", headers=student).json()
    assert phrases[0]["text_ky"] == "Мен үйдө жашайм" and phrases[0]["kind"] == "speaking"
    _err(client.get(f"{API}/phrase-sets/999/phrases", headers=student), 404)


# ---------------- grammar
def test_grammar_check_spec_example(client, student):
    r = client.post(f"{API}/grammar/check", headers=student, json={"text": "Менин үйлар чоң", "mode": "hybrid"})
    assert r.status_code == 200
    body = r.json()
    assert body["corrected"] == "Менин үйлөр чоң"
    e = body["errors"][0]
    assert (e["start"], e["end"], e["original"], e["suggestion"], e["type"], e["source"]) == \
        (6, 11, "үйлар", "үйлөр", "vowel_harmony", "rules")
    assert "attempt_id" in body


def test_grammar_modes_and_limits(client, student):
    _err(client.post(f"{API}/grammar/check", headers=student, json={"text": "Мен", "mode": "neural"}), 503,
         "model_unavailable")
    _err(client.post(f"{API}/grammar/check", headers=student, json={"text": "а" * 301}), 422, "validation_error")
    _err(client.post(f"{API}/grammar/check", headers=student, json={"text": "x", "mode": "magic"}), 422)


def test_writing_task_reference(client, student):
    sets = client.get(f"{API}/phrase-sets?type=writing", headers=student).json()
    ph = client.get(f"{API}/phrase-sets/{sets[0]['id']}/phrases", headers=student).json()[0]
    r = client.post(f"{API}/grammar/check", headers=student,
                    json={"text": "Менин үйлөрүм чоң", "phrase_id": ph["id"]}).json()
    assert r["errors"] == [] and r["matches_reference"] is True


# ---------------- pronunciation
def test_pronunciation_assess(client, student, speech_wav):
    r = client.post(f"{API}/pronunciation/assess", headers=student, data={"phrase_id": "1"},
                    files={"audio": ("rec.wav", speech_wav, "audio/wav")})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["phrase"] == "Мен үйдө жашайм" and body["status"] in ("ok", "wrong_phrase")
    assert body["model_version"].startswith("pron-")
    att = client.get(f"{API}/attempts/{body['attempt_id']}", headers=student).json()
    assert att["has_audio"] is True and att["kind"] == "speaking"
    audio = client.get(f"{API}/attempts/{body['attempt_id']}/audio", headers=student)
    assert audio.status_code == 200 and audio.content[:4] == b"RIFF"


def test_pronunciation_bad_audio(client, student):
    files = lambda data: {"audio": ("rec.webm", data, "audio/webm")}  # noqa: E731
    _err(client.post(f"{API}/pronunciation/assess", headers=student, data={"phrase_id": "1"}, files=files(b"")),
         422, "audio_empty")
    silent = to_wav_bytes(np.zeros(16000, dtype=np.float32))
    _err(client.post(f"{API}/pronunciation/assess", headers=student, data={"phrase_id": "1"}, files=files(silent)),
         422, "audio_silent")
    long = to_wav_bytes((0.3 * np.sin(np.arange(16000 * 12) / 5)).astype(np.float32))
    _err(client.post(f"{API}/pronunciation/assess", headers=student, data={"phrase_id": "1"}, files=files(long)),
         422, "audio_too_long")
    _err(client.post(f"{API}/pronunciation/assess", headers=student, files=files(silent)), 422, "text_required")
    _err(client.post(f"{API}/pronunciation/assess", headers=student, data={"phrase_id": "999"}, files=files(silent)),
         404)


def test_no_voice_stored_without_consent(client, speech_wav):
    r = client.post(f"{API}/auth/register", json={"email": "n@c.com", "password": "password123"})
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    body = client.post(f"{API}/pronunciation/assess", headers=h, data={"text": "Мен үйдө жашайм"},
                       files={"audio": ("r.wav", speech_wav, "audio/wav")}).json()
    assert client.get(f"{API}/attempts/{body['attempt_id']}", headers=h).json()["has_audio"] is False


# ---------------- attempts / profile / next
def test_history_profile_next_and_delete(client, student, speech_wav):
    for text in ("Менин үйлар чоң", "Көздар", "коп китеп"):
        client.post(f"{API}/grammar/check", headers=student, json={"text": text})
    client.post(f"{API}/pronunciation/assess", headers=student, data={"phrase_id": "1"},
                files={"audio": ("r.wav", speech_wav, "audio/wav")})
    page = client.get(f"{API}/attempts?kind=writing", headers=student).json()
    assert page["total"] == 3 and len(page["items"]) == 3
    prof = client.get(f"{API}/users/me/error-profile", headers=student).json()
    assert prof["total_attempts"] == 4
    top = prof["items"][0]
    assert top["code"] == "vowel_harmony" and top["count"] == 2 and top["label"]
    nxt = client.get(f"{API}/exercises/next?limit=3", headers=student).json()
    assert len(nxt) == 3
    assert any("vowel_harmony" in p["target_grammar"] for p in nxt)

    r = client.delete(f"{API}/users/me/data", headers=student).json()
    assert r["deleted_attempts"] == 4
    assert client.get(f"{API}/attempts", headers=student).json()["total"] == 0


def test_delete_account(client, student):
    client.delete(f"{API}/users/me/data?delete_account=true", headers=student)
    _err(client.get(f"{API}/users/me", headers=student), 401)


# ---------------- admin
def test_admin_forbidden_for_student(client, student):
    _err(client.get(f"{API}/admin/stats", headers=student), 403, "forbidden")


def test_admin_crud_and_reference_audio(client, admin, student, speech_wav):
    s = client.post(f"{API}/admin/phrase-sets", headers=admin,
                    json={"title": "Тест", "type": "speaking", "level": "A2"}).json()
    p = client.post(f"{API}/admin/phrases", headers=admin,
                    json={"set_id": s["id"], "text_ky": "Жаңы жыл", "target_sounds": ["ң"]}).json()
    p = client.put(f"{API}/admin/phrases/{p['id']}", headers=admin, json={"translation_ru": "Новый год"}).json()
    assert p["translation_ru"] == "Новый год"
    p = client.post(f"{API}/admin/phrases/{p['id']}/reference-audio", headers=admin,
                    files={"audio": ("ref.wav", speech_wav, "audio/wav")}).json()
    assert p["reference_audio_url"].endswith(f"/phrases/{p['id']}/reference-audio")
    audio = client.get(f"{API}/phrases/{p['id']}/reference-audio")
    assert audio.status_code == 200 and audio.headers["content-type"] == "audio/wav"
    assert client.delete(f"{API}/admin/phrases/{p['id']}", headers=admin).status_code == 204
    assert client.delete(f"{API}/admin/phrase-sets/{s['id']}", headers=admin).status_code == 204
    stats = client.get(f"{API}/admin/stats", headers=admin).json()
    assert stats["users"] == 2 and stats["phrase_sets"] == 5


def test_api_key_access_and_rate_limit(client, admin):
    k = client.post(f"{API}/admin/api-keys", headers=admin, json={"owner": "partner", "rate_limit": 2}).json()
    h = {"X-API-Key": k["key"]}
    assert client.post(f"{API}/grammar/check", headers=h, json={"text": "коп"}).status_code == 200
    r = client.post(f"{API}/grammar/check", headers=h, json={"text": "коп"})
    assert r.status_code == 200 and "attempt_id" not in r.json()
    _err(client.post(f"{API}/grammar/check", headers=h, json={"text": "коп"}), 429, "rate_limited")
    _err(client.post(f"{API}/grammar/check", headers={"X-API-Key": "sk_wrong"}, json={"text": "коп"}), 401,
         "invalid_api_key")
    client.delete(f"{API}/admin/api-keys/{k['id']}", headers=admin)
    _err(client.post(f"{API}/grammar/check", headers=h, json={"text": "коп"}), 401)


def test_health(client):
    assert client.get("/api/health").json()["status"] == "ok"
