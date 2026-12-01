"""Baseline for the experiments (section 7): recognize the whole phrase and compare words.

It tells *which word* is wrong but not which sound, so every letter of a mismatched
word is flagged. The main method must beat its F1 at the sound level.
"""

from __future__ import annotations

import difflib

from ..text import normalize_with_map
from .acoustic import AcousticModel
from .align import greedy_decode
from .audio import preprocess


def word_spans(text: str) -> list[tuple[str, list[int]]]:
    norm, src = normalize_with_map(text)
    words: list[tuple[str, list[int]]] = []
    cur, idx = "", []
    for ch, i in zip(norm, src):
        if ch == " ":
            if cur:
                words.append((cur, idx))
            cur, idx = "", []
        else:
            cur += ch
            idx.append(i)
    if cur:
        words.append((cur, idx))
    return words


def compare_words(expected: str, recognized: str) -> dict[int, bool]:
    """Return {letter_index: is_error} from a word-level diff."""
    exp = word_spans(expected)
    rec = recognized.split()
    sm = difflib.SequenceMatcher(None, [w for w, _ in exp], rec, autojunk=False)
    flags: dict[int, bool] = {}
    for tag, i1, i2, _, _ in sm.get_opcodes():
        for w in range(i1, i2):
            for li in exp[w][1]:
                flags[li] = tag != "equal"
    return flags


def assess_baseline(model: AcousticModel, audio: bytes, text: str) -> dict[int, bool]:
    checked = preprocess(audio)
    lp = model.log_probs(checked.samples)
    id2tok = {v: k for k, v in model.vocab.items()}
    delim = getattr(model, "word_delimiter", "|")
    recognized = greedy_decode(lp, id2tok, model.blank_id).replace(delim, " ")
    return compare_words(text, recognized)
