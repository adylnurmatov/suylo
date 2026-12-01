"""Evaluation metrics: P/R/F1 for mispronunciation detection, F0.5 for GEC (section 14)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass
class PRF:
    tp: int = 0
    fp: int = 0
    fn: int = 0

    def add(self, other: "PRF") -> "PRF":
        return PRF(self.tp + other.tp, self.fp + other.fp, self.fn + other.fn)

    @property
    def precision(self) -> float:
        return self.tp / (self.tp + self.fp) if self.tp + self.fp else 0.0

    @property
    def recall(self) -> float:
        return self.tp / (self.tp + self.fn) if self.tp + self.fn else 0.0

    def f(self, beta: float = 1.0) -> float:
        p, r = self.precision, self.recall
        if p == 0 and r == 0:
            return 0.0
        b2 = beta * beta
        return (1 + b2) * p * r / (b2 * p + r)

    def as_dict(self, beta: float = 1.0) -> dict:
        return {"tp": self.tp, "fp": self.fp, "fn": self.fn, "precision": round(self.precision, 4),
                "recall": round(self.recall, 4), f"f{beta:g}": round(self.f(beta), 4)}


def detection_prf(pred: dict[int, bool], gold: dict[int, bool]) -> PRF:
    """Per-letter binary detection: True = mispronounced."""
    s = PRF()
    for k in set(pred) | set(gold):
        p, g = pred.get(k, False), gold.get(k, False)
        if p and g:
            s.tp += 1
        elif p and not g:
            s.fp += 1
        elif g and not p:
            s.fn += 1
    return s


def _edit_key(e: dict) -> tuple:
    return (e["start"], e["end"], e["suggestion"].lower())


def gec_prf(pred: Iterable[dict], gold: Iterable[dict]) -> PRF:
    """Edit-level matching (M2-style, exact span + exact correction)."""
    P = {_edit_key(e) for e in pred}
    G = {_edit_key(e) for e in gold}
    return PRF(len(P & G), len(P - G), len(G - P))
