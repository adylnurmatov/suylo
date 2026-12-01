"""Grammar checker facade: modes rules / neural / hybrid (G-5) and merging (section 8, step 5)."""

from __future__ import annotations

import os
import time
from pathlib import Path

from ..errors import SuyloError, TextError
from . import rules
from .edits import classify_edit, extract_edits
from .explain import explain
from .morph import ApertiumAnalyzer, is_known_form
from .neural import Corrector
from .tokenize import tokenize
from .types import GrammarError

MAX_CHARS = 300
MODES = ("rules", "neural", "hybrid")


class ModelUnavailable(SuyloError):
    code = "model_unavailable"
    http_status = 503


class WordValidator:
    """Is a word a well-formed Kyrgyz word form? Apertium → corpus word list → rule morphology."""

    def __init__(self, wordlist_path: str | None = None, apertium: ApertiumAnalyzer | None = None):
        self.apertium = apertium if apertium is not None else ApertiumAnalyzer(os.getenv("APERTIUM_KIR_DIR"))
        self.words: set[str] = set()
        p = Path(wordlist_path or os.getenv("GEC_WORDLIST", "")) if (wordlist_path or os.getenv("GEC_WORDLIST")) else None
        if p and p.exists():
            self.words = {w.strip().lower() for w in p.read_text(encoding="utf-8").splitlines() if w.strip()}

    def valid(self, word: str) -> bool:
        w = word.lower()
        if not w or not w[0].isalpha():
            return True
        if is_known_form(w) or w in self.words:
            return True
        return bool(self.apertium.known(w))

    def valid_text(self, text: str) -> bool:
        return all(self.valid(t.text) for t in tokenize(text) if t.is_word)


def apply_edits(text: str, edits: list[GrammarError]) -> str:
    out = text
    for e in sorted(edits, key=lambda e: e.start, reverse=True):
        out = out[: e.start] + e.suggestion + out[e.end:]
    return out


class GrammarChecker:
    def __init__(self, neural: Corrector | None = None, validator: WordValidator | None = None,
                 version: str = "gec-0.1"):
        self.neural = neural
        self.validator = validator or WordValidator()
        self.version = version + (f"/{neural.name}" if neural else "/rules-only")

    def _neural_edits(self, text: str) -> list[GrammarError]:
        if self.neural is None:
            raise ModelUnavailable("Нейросетевая модель грамматики не загружена")
        corrected = self.neural.correct(text)
        return [explain(classify_edit(e)) for e in extract_edits(text, corrected, "neural")]

    def check(self, text: str, mode: str = "hybrid") -> dict:
        t0 = time.perf_counter()
        if mode not in MODES:
            raise TextError(f"Неизвестный режим: {mode}", code="invalid_mode")
        if text is None or not text.strip():
            raise TextError("Пустой текст", code="text_empty")
        if len(text) > MAX_CHARS:
            raise TextError(f"Текст длиннее {MAX_CHARS} символов", code="text_too_long")

        notes: list[str] = []
        if mode == "rules":
            errors = rules.check(text)
        elif mode == "neural":
            errors = self._neural_edits(text)
        else:
            errors = rules.check(text)
            if self.neural is None:
                notes.append("neural_unavailable")
            else:
                for e in self._neural_edits(text):
                    if any(e.overlaps(r) or (e.start == e.end == r.start) for r in errors):
                        continue  # rules have priority
                    if not self.validator.valid_text(e.suggestion):
                        continue  # neural fix rejected: corrected word is not a valid form
                    errors.append(e)
                errors.sort(key=lambda e: e.start)

        return {
            "text": text,
            "corrected": apply_edits(text, errors),
            "errors": [e.to_dict() for e in errors],
            "mode": mode,
            "model_version": self.version,
            "latency_ms": int((time.perf_counter() - t0) * 1000),
            **({"notes": notes} if notes else {}),
        }
