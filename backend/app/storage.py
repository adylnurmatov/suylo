"""File storage abstraction (section 6): save / open / delete / url.

STORAGE_BACKEND=local → LocalStorage (data/audio/...), STORAGE_BACKEND=s3 → S3Storage (MinIO/S3).
Only the relative key is stored in the database, so switching backends needs no DB migration.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Protocol

from .config import get_settings


class Storage(Protocol):
    def save(self, key: str, data: bytes, content_type: str | None = None) -> str: ...
    def open(self, key: str) -> bytes: ...
    def delete(self, key: str) -> None: ...
    def exists(self, key: str) -> bool: ...
    def url(self, key: str) -> str | None: ...


def _safe_key(key: str) -> str:
    key = key.replace("\\", "/").lstrip("/")
    if ".." in key.split("/"):
        raise ValueError("invalid storage key")
    return key


class LocalStorage:
    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        p = (self.root / _safe_key(key)).resolve()
        if self.root not in p.parents:
            raise ValueError("invalid storage key")
        return p

    def save(self, key: str, data: bytes, content_type: str | None = None) -> str:
        p = self._path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_bytes(data)
        os.replace(tmp, p)
        return _safe_key(key)

    def open(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def delete(self, key: str) -> None:
        p = self._path(key)
        if p.exists():
            p.unlink()

    def exists(self, key: str) -> bool:
        return self._path(key).exists()

    def url(self, key: str) -> str | None:
        return None  # served by the API (auth-checked endpoints)


class S3Storage:
    def __init__(self, bucket: str, endpoint_url: str | None, access_key: str | None, secret_key: str | None):
        import boto3  # optional dependency

        self.bucket = bucket
        self.client = boto3.client("s3", endpoint_url=endpoint_url, aws_access_key_id=access_key,
                                   aws_secret_access_key=secret_key)

    def save(self, key: str, data: bytes, content_type: str | None = None) -> str:
        key = _safe_key(key)
        extra = {"ContentType": content_type} if content_type else {}
        self.client.put_object(Bucket=self.bucket, Key=key, Body=data, **extra)
        return key

    def open(self, key: str) -> bytes:
        return self.client.get_object(Bucket=self.bucket, Key=_safe_key(key))["Body"].read()

    def delete(self, key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=_safe_key(key))

    def exists(self, key: str) -> bool:
        try:
            self.client.head_object(Bucket=self.bucket, Key=_safe_key(key))
            return True
        except Exception:
            return False

    def url(self, key: str) -> str | None:
        return self.client.generate_presigned_url("get_object", Params={"Bucket": self.bucket, "Key": key},
                                                  ExpiresIn=3600)


_storage: Storage | None = None


def get_storage() -> Storage:
    global _storage
    if _storage is None:
        s = get_settings()
        if s.storage_backend == "s3":
            _storage = S3Storage(s.s3_bucket, s.s3_endpoint_url, s.s3_access_key, s.s3_secret_key)
        else:
            _storage = LocalStorage(Path(s.data_dir) / "audio")
    return _storage


def set_storage(storage: Storage | None) -> None:
    global _storage
    _storage = storage


def attempt_audio_key(user_id: int, attempt_id: int, ext: str = "wav") -> str:
    return f"attempts/{user_id}/{attempt_id}.{ext}"


def reference_audio_key(phrase_id: int, ext: str = "wav") -> str:
    return f"reference/{phrase_id}.{ext}"
