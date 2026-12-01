"""End-to-end pronunciation assessment pipeline (section 7, steps 1–10)."""

from __future__ import annotations

import difflib
import json
import math
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from ..errors import TextError
from ..g2p import IOTATED
from ..phonology import VOWELS
from ..text import normalize, normalize_with_map
from .acoustic import AcousticModel, MockCTCModel
from .align import AlignmentError, forced_align, gop_scores, greedy_decode
from .audio import preprocess
from .hints import CONFUSIONS, hint_for

DEFAULT_CALIBRATION = {
    "version": "default",
    "default": {"center": 0.0, "scale": 1.5, "correct": 70.0, "error": 40.0},
    "phones": {},
    "wrong_phrase": {"low_score": 15.0, "max_low_share": 0.5, "min_similarity": 0.3},
    "target_sound_weight": 2.0,
}

# Fallbacks when the model alphabet lacks a sound.
_FALLBACK = {"э": "е", "ё": "о", "ъ": None, "ь": None}


@dataclass
class Unit:
    phone: str
    token: int
    letter_index: int | None   # None for word delimiters (not scored)


@dataclass
class LetterResult:
    char: str
    index: int
    score: int
    verdict: str
    likely_said: str | None = None
    hint: str | None = None
    start_s: float | None = None
    end_s: float | None = None

    def to_dict(self) -> dict:
        d = {"char": self.char, "index": self.index, "score": self.score, "verdict": self.verdict}
        if self.likely_said:
            d["likely_said"] = self.likely_said
        if self.hint:
            d["hint"] = self.hint
        if self.start_s is not None:
            d["start_s"] = round(self.start_s, 2)
            d["end_s"] = round(self.end_s or self.start_s, 2)
        return d


@dataclass
class Assessment:
    phrase: str
    overall_score: int
    status: str  # ok | wrong_phrase
    letters: list[LetterResult]
    recognized: str
    model_version: str
    latency_ms: int
    audio_duration_s: float
    extra: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "phrase": self.phrase,
            "overall_score": self.overall_score,
            "status": self.status,
            "letters": [l.to_dict() for l in self.letters],
            "recognized": self.recognized,
            "model_version": self.model_version,
            "latency_ms": self.latency_ms,
            "audio_duration_s": round(self.audio_duration_s, 2),
            **self.extra,
        }


def load_calibration(path: str | Path | None) -> dict:
    cal = json.loads(json.dumps(DEFAULT_CALIBRATION))
    if path and Path(path).exists():
        user = json.loads(Path(path).read_text(encoding="utf-8"))
        for k, v in user.items():
            if isinstance(v, dict) and isinstance(cal.get(k), dict):
                cal[k].update(v)
            else:
                cal[k] = v
    return cal


class PronunciationAssessor:
    def __init__(self, model: AcousticModel, calibration: dict | None = None, version: str = "pron-0.1"):
        self.model = model
        self.cal = calibration or load_calibration(None)
        self.version = f"{version}/{model.name}/{self.cal.get('version', 'default')}"
        self.id2tok = {v: k for k, v in model.vocab.items()}
        self.delim = getattr(model, "word_delimiter", None)
        self.delim_id = model.vocab.get(self.delim) if self.delim else None

    # ---------- text → target units ----------
    def build_units(self, text: str) -> list[Unit]:
        norm, src = normalize_with_map(text)
        vocab = self.model.vocab
        units: list[Unit] = []
        prev = " "
        for ch, idx in zip(norm, src):
            if ch == " ":
                if self.delim_id is not None and units and units[-1].letter_index is not None:
                    units.append(Unit(self.delim, self.delim_id, None))
                prev = " "
                continue
            for phone in self._phones_for(ch, prev):
                tok = vocab.get(phone)
                if tok is None and phone in _FALLBACK and _FALLBACK[phone]:
                    tok = vocab.get(_FALLBACK[phone])
                if tok is not None:
                    units.append(Unit(phone, tok, idx))
            prev = ch
        while units and units[-1].letter_index is None:
            units.pop()
        if not any(u.letter_index is not None for u in units):
            raise TextError("Во фразе нет кыргызских букв", code="text_empty")
        return units

    def _phones_for(self, ch: str, prev: str) -> list[str]:
        vocab = self.model.vocab
        if ch in vocab:  # grapheme model knows the letter itself — align it directly
            return [ch]
        if ch in IOTATED:
            return ["й", IOTATED[ch]]
        if ch == "е" and (prev == " " or prev in VOWELS):
            return ["й", "э"]
        return [ch]

    # ---------- scoring ----------
    def _phone_params(self, phone: str) -> dict:
        p = dict(self.cal["default"])
        p.update(self.cal.get("phones", {}).get(phone, {}))
        return p

    def _to_score(self, gop: float, phone: str) -> float:
        p = self._phone_params(phone)
        z = (gop - p["center"]) / max(p["scale"], 1e-6)
        return 100.0 / (1.0 + math.exp(-max(min(z, 50), -50)))

    def _verdict(self, score: float, phone: str) -> str:
        p = self._phone_params(phone)
        if score >= p["correct"]:
            return "correct"
        if score < p["error"]:
            return "error"
        return "uncertain"

    def assess(self, audio: bytes | np.ndarray, text: str, target_sounds: list[str] | None = None,
               ) -> Assessment:
        t0 = time.perf_counter()
        if not text or not text.strip():
            raise TextError("Пустая фраза", code="text_empty")
        if len(text) > 300:
            raise TextError("Фраза слишком длинная", code="text_too_long")
        units = self.build_units(text)
        checked = preprocess(audio)
        if isinstance(self.model, MockCTCModel):
            self.model.set_expected([u.token for u in units])
        lp = self.model.log_probs(checked.samples)
        recognized = greedy_decode(lp, self.id2tok, self.model.blank_id).replace(self.delim or "|", " ").strip()

        try:
            segs = forced_align(lp, [u.token for u in units], self.model.blank_id)
        except AlignmentError:
            return self._wrong_phrase(text, recognized, checked.duration_s, t0, reason="alignment_failed")

        ignore = {self.delim_id} if self.delim_id is not None else set()
        ignore |= {i for t, i in self.model.vocab.items() if t.startswith("<") or t in ("[pad]", "[unk]")}
        gops = gop_scores(lp, segs, self.model.blank_id, ignore=ignore)

        # aggregate units → letters (min over units of a letter)
        per_letter: dict[int, dict] = {}
        for u, g, s in zip(units, gops, segs):
            if u.letter_index is None:
                continue
            score = self._to_score(g["gop"], u.phone)
            cur = per_letter.get(u.letter_index)
            if cur is None or score < cur["score"]:
                per_letter[u.letter_index] = {"score": score, "phone": u.phone, "gop": g, "seg": s}

        letters: list[LetterResult] = []
        weights: list[float] = []
        scores: list[float] = []
        targets = {t.lower() for t in (target_sounds or [])}
        tw = float(self.cal.get("target_sound_weight", 2.0))
        for idx in sorted(per_letter):
            info = per_letter[idx]
            phone = info["phone"]
            score = info["score"]
            verdict = self._verdict(score, phone)
            likely, hint = None, None
            if verdict != "correct":
                likely = self._diagnose(phone, info["gop"])
                hint = hint_for(phone, likely)
            seg = info["seg"]
            letters.append(LetterResult(
                char=text[idx], index=idx, score=int(round(score)), verdict=verdict,
                likely_said=likely, hint=hint,
                start_s=seg.start * self.model.frame_s, end_s=seg.end * self.model.frame_s,
            ))
            scores.append(score)
            weights.append(tw if phone in targets or text[idx].lower() in targets else 1.0)

        overall = float(np.average(scores, weights=weights)) if scores else 0.0
        wp = self.cal["wrong_phrase"]
        low_share = float(np.mean([s < wp["low_score"] for s in scores])) if scores else 1.0
        similarity = difflib.SequenceMatcher(None, normalize(text).replace(" ", ""),
                                             recognized.replace(" ", "")).ratio()
        if low_share > wp["max_low_share"] or similarity < wp["min_similarity"]:
            return self._wrong_phrase(text, recognized, checked.duration_s, t0,
                                      reason="low_match", similarity=similarity, low_share=low_share)

        return Assessment(
            phrase=text, overall_score=int(round(overall)), status="ok", letters=letters,
            recognized=recognized, model_version=self.version,
            latency_ms=int((time.perf_counter() - t0) * 1000), audio_duration_s=checked.duration_s,
            extra={"similarity": round(similarity, 3)},
        )

    def _diagnose(self, phone: str, g: dict) -> str | None:
        """P-4: if a typical substitute is stronger than the target on the segment, report it."""
        mean_lp = g["mean_lp"]
        target_lp = g["target_lp"]
        best, best_lp = None, -np.inf
        for alt in CONFUSIONS.get(phone, []):
            tid = self.model.vocab.get(alt)
            if tid is None:
                continue
            if mean_lp[tid] > best_lp:
                best, best_lp = alt, float(mean_lp[tid])
        if best is not None and best_lp > target_lp:
            return best
        comp = self.id2tok.get(g["competitor"])
        if comp and len(comp) == 1 and comp.isalpha() and float(mean_lp[g["competitor"]]) > target_lp:
            return comp
        return None

    def _wrong_phrase(self, text: str, recognized: str, dur: float, t0: float, **extra) -> Assessment:
        return Assessment(
            phrase=text, overall_score=0, status="wrong_phrase", letters=[], recognized=recognized,
            model_version=self.version, latency_ms=int((time.perf_counter() - t0) * 1000),
            audio_duration_s=dur,
            extra={"message": "Похоже, была произнесена другая фраза. Прочитайте фразу на экране.",
                   **{k: (round(v, 3) if isinstance(v, float) else v) for k, v in extra.items()}},
        )
