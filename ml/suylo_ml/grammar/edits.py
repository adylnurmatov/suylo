"""Edit extraction (section 8, step 6) and classification of neural edits (step 7)."""

from __future__ import annotations

import difflib

from ..phonology import VOWELS, strip_special
from .morph import CASES, analyze, best_parse
from .rules import classify_parse
from .tokenize import tokenize
from .types import CASE, CONSONANT_ASSIMILATION, ORTHOGRAPHY, OTHER, VOWEL_HARMONY, GrammarError


def extract_edits(original: str, corrected: str, source: str = "neural") -> list[GrammarError]:
    """Word-level diff between the original and a corrected sentence, with char offsets in the original."""
    a = [t for t in tokenize(original)]
    b = [t for t in tokenize(corrected)]
    sm = difflib.SequenceMatcher(None, [t.text for t in a], [t.text for t in b], autojunk=False)
    edits: list[GrammarError] = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        if tag == "replace" and (i2 - i1) == (j2 - j1):
            for ta, tb in zip(a[i1:i2], b[j1:j2]):
                edits.append(GrammarError(ta.start, ta.end, ta.text, tb.text, OTHER, source))
            continue
        if i1 < i2:
            start, end = a[i1].start, a[i2 - 1].end
        else:  # pure insertion: anchor at the next token (or end of text)
            start = end = a[i1].start if i1 < len(a) else len(original)
        sugg = corrected[b[j1].start:b[j2 - 1].end] if j1 < j2 else ""
        edits.append(GrammarError(start, end, original[start:end], sugg, OTHER, source))
    return edits


def _diff_kind(a: str, b: str) -> str | None:
    if len(a) != len(b):
        return None
    kinds = {("v" if (x in VOWELS or y in VOWELS) else "c") for x, y in zip(a, b) if x != y}
    if kinds == {"v"}:
        return VOWEL_HARMONY
    if kinds == {"c"}:
        return CONSONANT_ASSIMILATION
    return None


def classify_edit(e: GrammarError) -> GrammarError:
    o, s = e.original.lower(), e.suggestion.lower()
    if not o or not s or " " in o or " " in s:
        e.type = OTHER
        return e
    if o != s and strip_special(o) == strip_special(s):
        e.type = ORTHOGRAPHY
        e.details.setdefault("stem", s)
        return e
    # If the rule morphology can parse the original and regenerates exactly the suggestion, reuse it.
    for p in analyze(o):
        if p.correct == s:
            e.type, details = classify_parse(p)
            e.details.update(details)
            return e
    ps = best_parse(s)
    po = best_parse(o, open_vocab=True)
    if ps and ps.is_correct and po and po.morphemes and ps.morphemes:
        if po.morphemes[-1] in CASES and ps.morphemes[-1] in CASES and po.morphemes[-1] != ps.morphemes[-1]:
            e.type = CASE
            e.details.update({"morpheme": ps.morphemes[-1], "expected_affix": ps.correct_affixes[-1]})
            return e
    # common prefix = stem guess; classify by the differing tail
    k = 0
    while k < min(len(o), len(s)) and o[k] == s[k]:
        k += 1
    kind = _diff_kind(o[k:], s[k:]) if k >= 2 else None
    if kind:
        e.type = kind
        e.details.update({"base": s[:k], "expected_affix": s[k:]})
    else:
        e.type = OTHER
    return e
