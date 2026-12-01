"""Synthetic error generator (section 8): clean sentence → (noisy sentence, edits).

Error types and default shares (to be tuned with the consultant to match real learner data):

| type                    | how                                            | example              |
|-------------------------|------------------------------------------------|----------------------|
| vowel_harmony           | wrong vowel in an affix                        | үйлөр → үйлар        |
| consonant_assimilation  | wrong л/д/т, г/к, н/д/т at affix start         | китептер → китепдер  |
| orthography             | ө→о, ү→у, ң→н                                  | көп → коп            |
| case                    | wrong case affix / neighbouring case           | үйгө → үйдө          |
| missing_possessive      | possessive affix dropped                       | үйүм → үй            |
| affix_order             | possessive before plural                       | үйлөрүм → үйүмдөр    |
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass
from typing import Iterable, Iterator

from ..phonology import SPECIAL_LETTERS, VOWELS
from .morph import CASES, POSS, best_parse, generate
from .tokenize import tokenize
from .types import AFFIX_ORDER, CASE, CONSONANT_ASSIMILATION, ORTHOGRAPHY, OTHER, VOWEL_HARMONY

DEFAULT_WEIGHTS = {
    VOWEL_HARMONY: 0.30,
    CONSONANT_ASSIMILATION: 0.20,
    ORTHOGRAPHY: 0.25,
    CASE: 0.15,
    "missing_possessive": 0.05,
    AFFIX_ORDER: 0.05,
}
LOW = "аеоө"
HIGH = "ыиуү"
CONS_FAMILIES = ["лдт", "гк", "ндт"]
NEIGHBOUR_CASE = {"DAT": ["LOC", "ACC"], "LOC": ["DAT", "ABL"], "ABL": ["LOC"], "ACC": ["GEN", "DAT"], "GEN": ["ACC"]}


@dataclass
class Corruption:
    type: str
    original: str   # clean word
    noisy: str      # corrupted word


def _affix_positions(word: str, p) -> list[tuple[int, str]]:
    """Positions (in word) of each affix start with its surface."""
    pos = len(word) - sum(map(len, p.written_affixes))
    out = []
    for a in p.written_affixes:
        out.append((pos, a))
        pos += len(a)
    return out


def corrupt_word(word: str, etype: str, rng: random.Random) -> str | None:
    w = word.lower()
    if etype == ORTHOGRAPHY:
        idx = [i for i, c in enumerate(w) if c in SPECIAL_LETTERS]
        if not idx:
            return None
        i = rng.choice(idx)
        return w[:i] + SPECIAL_LETTERS[w[i]] + w[i + 1:]

    p = best_parse(w, open_vocab=True)
    if not p or not p.is_correct or not p.morphemes:
        return None
    affixes = _affix_positions(w, p)

    if etype == VOWEL_HARMONY:
        opts = []
        for start, a in affixes:
            for j, c in enumerate(a):
                series = LOW if c in LOW else HIGH if c in HIGH else None
                if series:
                    for alt in series:
                        if alt != c:
                            opts.append((start + j, alt))
        if not opts:
            return None
        i, alt = rng.choice(opts)
        return w[:i] + alt + w[i + 1:]

    if etype == CONSONANT_ASSIMILATION:
        opts = []
        for start, a in affixes:
            if a and a[0] not in VOWELS:
                for fam in CONS_FAMILIES:
                    if a[0] in fam:
                        opts += [(start, alt) for alt in fam if alt != a[0]]
                        break
        if not opts:
            return None
        i, alt = rng.choice(opts)
        return w[:i] + alt + w[i + 1:]

    if etype == CASE:
        if p.morphemes[-1] not in CASES:
            return None
        alt_case = rng.choice(NEIGHBOUR_CASE[p.morphemes[-1]])
        noisy, _ = generate(p.stem, p.morphemes[:-1] + (alt_case,), p.pos)
        return noisy if noisy != w else None

    if etype == "missing_possessive":
        if not any(m in POSS for m in p.morphemes):
            return None
        seq = tuple(m for m in p.morphemes if m not in POSS)
        noisy = generate(p.stem, seq, p.pos)[0] if seq else p.stem
        return noisy if noisy != w else None

    if etype == AFFIX_ORDER:
        ms = p.morphemes
        if len(ms) < 2 or ms[0] != "PL" or ms[1] not in POSS:
            return None
        acc, _ = generate(p.stem, (ms[1],), p.pos)
        pl, _ = generate(acc, ("PL",), "N")  # plural attached after the possessive
        rest = ms[2:]
        noisy = generate(pl, rest, "N")[0] if rest else pl
        return noisy if noisy != w else None
    return None


def _match_case(template: str, word: str) -> str:
    return word[:1].upper() + word[1:] if template[:1].isupper() else word


class ErrorGenerator:
    def __init__(self, weights: dict[str, float] | None = None, seed: int = 13,
                 p_clean: float = 0.15, p_two: float = 0.25):
        self.weights = weights or DEFAULT_WEIGHTS
        self.rng = random.Random(seed)
        self.p_clean = p_clean
        self.p_two = p_two

    def _pick_type(self) -> str:
        types, ws = zip(*self.weights.items())
        return self.rng.choices(types, weights=ws, k=1)[0]

    def corrupt(self, sentence: str) -> dict:
        toks = [t for t in tokenize(sentence) if t.is_word]
        n_err = 0 if self.rng.random() < self.p_clean else (2 if self.rng.random() < self.p_two else 1)
        chosen: dict[int, tuple[str, str]] = {}
        attempts = 0
        while len(chosen) < n_err and attempts < 12 and toks:
            attempts += 1
            etype = self._pick_type()
            ti = self.rng.randrange(len(toks))
            if ti in chosen:
                continue
            noisy = corrupt_word(toks[ti].text, etype, self.rng)
            if noisy:
                chosen[ti] = (etype, _match_case(toks[ti].text, noisy))
        # build noisy sentence and edits (offsets in the noisy text)
        out, edits, pos, shift = [], [], 0, 0
        for ti, t in enumerate(toks):
            out.append(sentence[pos:t.start])
            if ti in chosen:
                etype, noisy = chosen[ti]
                start = t.start + shift
                edits.append({"start": start, "end": start + len(noisy), "original": noisy,
                              "suggestion": t.text,
                              "type": etype if etype != "missing_possessive" else OTHER,
                              "subtype": etype})
                out.append(noisy)
                shift += len(noisy) - len(t.text)
            else:
                out.append(t.text)
            pos = t.end
        out.append(sentence[pos:])
        return {"src": "".join(out), "tgt": sentence, "edits": edits}

    def run(self, sentences: Iterable[str]) -> Iterator[dict]:
        for s in sentences:
            s = s.strip()
            if 3 <= len(s) <= 300:
                yield self.corrupt(s)


def write_jsonl(rows: Iterable[dict], path: str) -> int:
    n = 0
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
            n += 1
    return n
