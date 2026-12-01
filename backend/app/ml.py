"""Model registry: models are loaded into memory once at server start (section 6)."""

from __future__ import annotations

import logging
import threading

from suylo_ml.grammar import GrammarChecker, WordValidator, load_corrector
from suylo_ml.pronunciation import PronunciationAssessor, load_calibration, load_model

from .config import get_settings
from .errors import ApiError

log = logging.getLogger("suylo.ml")


class Registry:
    def __init__(self) -> None:
        self.assessor: PronunciationAssessor | None = None
        self.grammar: GrammarChecker | None = None
        self.pron_error: str | None = None
        self._lock = threading.Lock()

    def load(self) -> None:
        s = get_settings()
        with self._lock:
            if self.grammar is None:
                corrector = load_corrector(s.gec_model_path) if s.gec_model_path else None
                if s.gec_model_path and corrector is None:
                    log.warning("GEC model at %s could not be loaded; hybrid mode falls back to rules", s.gec_model_path)
                self.grammar = GrammarChecker(neural=corrector, validator=WordValidator(s.gec_wordlist))
            if self.assessor is None:
                try:
                    import os

                    os.environ.setdefault("PRON_MODEL_ID", s.pron_model_id)
                    model = load_model(s.pron_backend)
                    self.assessor = PronunciationAssessor(model, load_calibration(s.calibration_path))
                    self.pron_error = None
                except Exception as e:  # keep the API up; pronunciation endpoints return 503
                    log.exception("pronunciation model failed to load")
                    self.pron_error = str(e)

    def get_assessor(self) -> PronunciationAssessor:
        if self.assessor is None:
            self.load()
        if self.assessor is None:
            raise ApiError(503, "model_unavailable", "Модель произношения не загружена",
                           {"reason": self.pron_error})
        return self.assessor

    def get_grammar(self) -> GrammarChecker:
        if self.grammar is None:
            self.load()
        assert self.grammar is not None
        return self.grammar

    def status(self) -> dict:
        return {
            "pronunciation": self.assessor.version if self.assessor else None,
            "pronunciation_error": self.pron_error,
            "grammar": self.grammar.version if self.grammar else None,
        }


registry = Registry()
