"""Domain errors with stable codes; the API maps them to a uniform JSON error format."""

from __future__ import annotations


class SuyloError(Exception):
    code = "error"
    http_status = 400

    def __init__(self, message: str, *, code: str | None = None, details: dict | None = None):
        super().__init__(message)
        self.message = message
        if code:
            self.code = code
        self.details = details or {}


class AudioError(SuyloError):
    """P-5: empty / silent / too quiet / noisy / undecodable / too long recording."""

    code = "audio_invalid"
    http_status = 422


class TextError(SuyloError):
    code = "text_invalid"
    http_status = 422
