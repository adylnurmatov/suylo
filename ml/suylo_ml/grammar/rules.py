"""High-precision rule layer (section 8, step 3).

* vowel harmony in affixes (үй + лөр, not үй + лар);
* affix-initial consonant (л/д/т, г/к, н/д/т) by the last sound of the base;
* case affixes and their variants, incl. verb government (бар- + DAT, жаша- + LOC);
* ө/ү/ң written as о/у/н in known words;
* affix order (plural before possessive) and irregular pronoun forms.
"""

from __future__ import annotations

from functools import lru_cache

from ..phonology import VOWELS, strip_special
from .explain import explain
from .lexicon import BLOCKED_PLAIN, IRREGULAR_PLURAL, LEXICON, PRONOUN_FIXES
from .morph import CASES, Parse, analyze, best_parse, edit_distance, generate, is_known_form
from .tokenize import Token, match_case, tokenize
from .types import (AFFIX_ORDER, CASE, CONSONANT_ASSIMILATION, ORTHOGRAPHY, OTHER,
                    VOWEL_HARMONY, GrammarError)

MOTION_DATIVE_VERBS = {"бар", "кел", "кир"}
STATIC_LOCATIVE_VERBS = {"жаша", "иште"}
MAX_EDIT = 3


@lru_cache(maxsize=1)
def _special_stems() -> list[str]:
    out = []
    for s in LEXICON:
        plain = strip_special(s)
        if plain != s and plain not in BLOCKED_PLAIN and plain not in LEXICON:
            out.append(s)
    return sorted(out, key=len, reverse=True)


def _vowel_consonant_diff(a: str, b: str) -> str:
    """'vowel' if a and b differ only in vowels, 'consonant' if only in consonants, else 'mixed'."""
    if len(a) != len(b):
        return "mixed"
    kinds = {("v" if (x in VOWELS or y in VOWELS) else "c") for x, y in zip(a, b) if x != y}
    if kinds == {"v"}:
        return "vowel"
    if kinds == {"c"}:
        return "consonant"
    return "mixed" if kinds else "same"


def classify_parse(p: Parse) -> tuple[str, dict]:
    stem_written = p.word[: len(p.word) - sum(map(len, p.written_affixes))]
    stem_correct = p.correct[: len(p.correct) - sum(map(len, p.correct_affixes))]
    if p.wrong_order:
        return AFFIX_ORDER, {"stem": p.stem}
    if p.stem in IRREGULAR_PLURAL and "PL" in p.morphemes:
        return OTHER, {"stem": p.stem, "reason": "irregular_plural"}
    if stem_written != stem_correct and p.written_affixes == p.correct_affixes:
        return ORTHOGRAPHY, {"stem": p.stem, "reason": "voicing"}
    acc = stem_correct
    for m, w, c in zip(p.morphemes, p.written_affixes, p.correct_affixes):
        if w != c:
            details = {"stem": p.stem, "morpheme": m, "expected_affix": c, "written_affix": w, "base": acc}
            kind = _vowel_consonant_diff(w, c)
            if kind == "vowel":
                return VOWEL_HARMONY, details
            if kind == "consonant":
                return CONSONANT_ASSIMILATION, details
            if m in CASES:
                return CASE, details
            # mixed: report by the first differing character
            for x, y in zip(w, c):
                if x != y:
                    return (VOWEL_HARMONY if (x in VOWELS or y in VOWELS) else CONSONANT_ASSIMILATION), details
            return OTHER, details
        acc += c
    if stem_written != stem_correct:
        return ORTHOGRAPHY, {"stem": p.stem, "reason": "voicing"}
    return OTHER, {"stem": p.stem}


def _err(tok: Token, suggestion: str, etype: str, details: dict) -> GrammarError:
    e = GrammarError(tok.start, tok.end, tok.text, match_case(tok.text, suggestion), etype, "rules",
                     details=details)
    return explain(e)


def check_token(tok: Token) -> tuple[GrammarError | None, Parse | None]:
    w = tok.lower
    if not tok.is_word or len(w) < 2:
        return None, None

    if w in PRONOUN_FIXES and PRONOUN_FIXES[w]:
        return _err(tok, PRONOUN_FIXES[w], CASE, {"reason": "pronoun"}), None

    parse = best_parse(w)
    if parse and parse.is_correct:
        return None, parse
    if w in LEXICON:
        return None, None

    # orthography: restore ө/ү/ң in known stems, then re-check affixes
    for s in _special_stems():
        k = len(s)
        if len(w) < k or strip_special(w[:k]) != strip_special(s) or w[:k] == s:
            continue
        if w[:k] in LEXICON:
            continue
        cand = s + w[k:]
        if cand in LEXICON or is_known_form(cand):
            return _err(tok, cand, ORTHOGRAPHY, {"stem": s}), best_parse(cand)
        cp = [p for p in analyze(cand) if p.stem == s]
        if cp:
            fixed = min(cp, key=lambda p: edit_distance(p.word, p.correct)).correct
            if edit_distance(cand, fixed) <= MAX_EDIT:
                return _err(tok, fixed, ORTHOGRAPHY, {"stem": s}), best_parse(fixed)

    if parse and not parse.is_correct and (parse.wrong_order or edit_distance(parse.word, parse.correct) <= MAX_EDIT):
        etype, details = classify_parse(parse)
        return _err(tok, parse.correct, etype, details), parse
    return None, parse


def _case_of(p: Parse | None) -> str | None:
    if not p or p.pos != "N" or not p.morphemes:
        return None
    last = p.morphemes[-1]
    return last if last in CASES else None


def _with_case(p: Parse, case: str) -> str:
    seq = tuple(m for m in p.morphemes if m not in CASES) + (case,)
    if p.wrong_order:
        seq = ("PL",) + tuple(m for m in seq if m != "PL")
    return generate(p.stem, seq, "N")[0]


def check(text: str) -> list[GrammarError]:
    tokens = tokenize(text)
    errors: list[GrammarError] = []
    parses: list[Parse | None] = []
    for tok in tokens:
        err, p = check_token(tok)
        parses.append(p)
        if err:
            errors.append(err)

    # verb government: look back up to 3 words from the verb for a noun in the wrong case
    flagged = {(e.start, e.end) for e in errors}
    for i, (tok, p) in enumerate(zip(tokens, parses)):
        if not p or p.pos != "V":
            continue
        want, bad, reason = None, None, None
        if p.stem in MOTION_DATIVE_VERBS:
            want, bad, reason = "DAT", "LOC", "motion_dative"
        elif p.stem in STATIC_LOCATIVE_VERBS:
            want, bad, reason = "LOC", "DAT", "static_locative"
        if not want:
            continue
        for j in range(max(0, i - 3), i):
            nt, np_ = tokens[j], parses[j]
            if _case_of(np_) == bad and (nt.start, nt.end) not in flagged and np_.is_correct:
                sugg = _with_case(np_, want)
                errors.append(_err(nt, sugg, CASE, {
                    "reason": reason, "verb": p.stem, "morpheme": want, "stem": np_.stem}))
                flagged.add((nt.start, nt.end))
    errors.sort(key=lambda e: e.start)
    return errors
