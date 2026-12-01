"""Finite-state-style Kyrgyz morphology: generation and analysis of affix chains.

Generation is progressive: each affix surface is chosen from the *accumulated* word
(last vowel → harmony, last sound → initial consonant). Analysis matches a word
against permissive affix templates (any vowel / any consonant of the family) so that
*wrong* forms written by learners can still be parsed and then regenerated correctly.

An optional Apertium analyzer (``apertium-kir``) is used, when installed, to validate
neural-network corrections (section 8, step 5).
"""

from __future__ import annotations

import itertools
import re
import shutil
import subprocess
from dataclasses import dataclass
from functools import lru_cache

from ..phonology import VOICELESS, VOWELS, high_vowel, last_sound, low_vowel
from .lexicon import IRREGULAR_PLURAL, LEXICON

LV = "аеоө"
HV = "ыиуү"
ANYV = "аеоөыиуүэ"

# ------------------------------------------------------------------ morpheme inventory

MORPHEME_NAMES_RU = {
    "PL": "множественного числа",
    "P1SG": "принадлежности 1-го лица (мой)",
    "P2SG": "принадлежности 2-го лица (твой)",
    "P3": "принадлежности 3-го лица (его/её)",
    "P1PL": "принадлежности 1-го лица мн. ч. (наш)",
    "GEN": "родительного падежа",
    "ACC": "винительного падежа",
    "DAT": "дательного падежа",
    "LOC": "местного падежа",
    "ABL": "исходного падежа",
    "PRS": "настоящего-будущего времени",
    "PST": "прошедшего времени",
    "V1SG": "лица (1 л. ед. ч.)",
    "V2SG": "лица (2 л. ед. ч.)",
    "V3": "лица (3 л.)",
    "V1PL": "лица (1 л. мн. ч.)",
    "V2PL": "лица (2 л. мн. ч.)",
    "PST1SG": "лица (1 л. ед. ч.)",
    "PST2SG": "лица (2 л. ед. ч.)",
    "PST3": "лица (3 л.)",
    "PST1PL": "лица (1 л. мн. ч.)",
    "PST2PL": "лица (2 л. мн. ч.)",
}

CASES = ("GEN", "ACC", "DAT", "LOC", "ABL")
POSS = ("P1SG", "P2SG", "P3", "P1PL")

# Permissive templates for analysis.
PERMISSIVE = {
    "PL": f"[лдт][{ANYV}]р",
    "P1SG": f"[{ANYV}]?м",
    "P2SG": f"[{ANYV}]?ң",
    "P3": f"с?[{ANYV}]",
    "P1PL": f"[{ANYV}]?б[{ANYV}]з",
    "GEN": f"н?[ндт][{ANYV}]н",
    "ACC": f"(?:[ндт][{ANYV}]|н)",
    "DAT": f"(?:[гкх][{ANYV}]|н[{ANYV}]|[{LV}])",
    "LOC": f"н?[дт][{ANYV}]",
    "ABL": f"н?[дт][{ANYV}]н",
    "PRS": f"(?:[{LV}]|й)",
    "V1SG": "м",
    "V2SG": f"с[{ANYV}]ң",
    "V3": "т",
    "V1PL": f"б[{ANYV}]з",
    "V2PL": f"с[{ANYV}]ң[{ANYV}]р",
    "PST": f"[дт][{ANYV}]",
    "PST1SG": "м",
    "PST2SG": "ң",
    "PST3": "",
    "PST1PL": "[кг]",
    "PST2PL": f"ң[{ANYV}]р",
}

NOUN_SEQS: list[tuple[str, ...]] = []
for pl, poss, case in itertools.product((False, True), (None,) + POSS, (None,) + CASES):
    seq = (("PL",) if pl else ()) + ((poss,) if poss else ()) + ((case,) if case else ())
    if seq:
        NOUN_SEQS.append(seq)
# Wrong order the learners produce: possessive before plural (үйүмдөр instead of үйлөрүм).
WRONG_ORDER_SEQS: list[tuple[str, ...]] = [
    (poss, "PL") + ((case,) if case else ()) for poss in POSS for case in (None,) + CASES
]
VERB_SEQS: list[tuple[str, ...]] = (
    [("PRS", p) for p in ("V1SG", "V2SG", "V3", "V1PL", "V2PL")]
    + [("PST", p) for p in ("PST1SG", "PST2SG", "PST3", "PST1PL", "PST2PL")]
)


def _voice_final(acc: str) -> str:
    if acc.endswith("п"):
        return acc[:-1] + "б"
    if acc.endswith("к"):
        return acc[:-1] + "г"
    return acc


def _cons(acc: str, after_vowel: str, voiceless: str, other: str) -> str:
    s = last_sound(acc)
    if s in VOWELS:
        return after_vowel
    if s in VOICELESS:
        return voiceless
    return other


def surface(acc: str, m: str, prev: str | None) -> str:
    """Surface form of morpheme ``m`` attached to the accumulated word ``acc``."""
    v_end = last_sound(acc) in VOWELS
    if m == "PL":
        s = last_sound(acc)
        c = "л" if (s in VOWELS or s in "йр") else ("т" if s in VOICELESS else "д")
        return c + low_vowel(acc) + "р"
    if m == "P1SG":
        return "м" if v_end else high_vowel(acc) + "м"
    if m == "P2SG":
        return "ң" if v_end else high_vowel(acc) + "ң"
    if m == "P3":
        return ("с" + high_vowel(acc)) if v_end else high_vowel(acc)
    if m == "P1PL":
        h = high_vowel(acc)
        return ("б" + h + "з") if v_end else (h + "б" + h + "з")
    if m == "GEN":
        return _cons(acc, "н", "т", "д") + high_vowel(acc) + "н"
    if m == "ACC":
        if prev == "P3":
            return "н"
        return _cons(acc, "н", "т", "д") + high_vowel(acc)
    if m == "DAT":
        if prev == "P3":
            return "н" + low_vowel(acc)
        if prev in ("P1SG", "P2SG"):
            return low_vowel(acc)
        return ("к" if last_sound(acc) in VOICELESS else "г") + low_vowel(acc)
    if m == "LOC":
        if prev == "P3":
            return "нд" + low_vowel(acc)
        return ("т" if last_sound(acc) in VOICELESS else "д") + low_vowel(acc)
    if m == "ABL":
        if prev == "P3":
            return "нд" + low_vowel(acc) + "н"
        return ("т" if last_sound(acc) in VOICELESS else "д") + low_vowel(acc) + "н"
    if m == "PRS":
        return "й" if v_end else low_vowel(acc)
    if m == "V1SG":
        return "м"
    if m == "V2SG":
        return "с" + high_vowel(acc) + "ң"
    if m == "V3":
        return "т"
    if m == "V1PL":
        return "б" + high_vowel(acc) + "з"
    if m == "V2PL":
        h = high_vowel(acc)
        return "с" + h + "ң" + low_vowel(acc + h) + "р"
    if m == "PST":
        return ("т" if last_sound(acc) in VOICELESS else "д") + high_vowel(acc)
    if m == "PST1SG":
        return "м"
    if m == "PST2SG":
        return "ң"
    if m == "PST3":
        return ""
    if m == "PST1PL":
        return "к"
    if m == "PST2PL":
        return "ң" + low_vowel(acc) + "р"
    raise KeyError(m)


def _voicing_applies(stem: str, pos: str) -> bool:
    if not stem.endswith(("п", "к")):
        return False
    if pos == "V":
        return True
    n_vowels = sum(1 for c in stem if c in VOWELS)
    return n_vowels >= 2


def generate(stem: str, morphemes: tuple[str, ...] | list[str], pos: str = "N") -> tuple[str, list[str]]:
    """Return the correct word and the list of affix surfaces."""
    if morphemes and morphemes[0] == "PL" and stem in IRREGULAR_PLURAL:
        acc = IRREGULAR_PLURAL[stem]
        parts = [acc[len(stem) - 1:]]
        rest = morphemes[1:]
        prev = "PL"
    else:
        acc = stem
        parts = []
        rest = morphemes
        prev = None
    for m in rest:
        suf = surface(acc, m, prev)
        if suf and suf[0] in VOWELS and len(acc) == len(stem) and _voicing_applies(stem, pos):
            acc = _voice_final(acc)
        acc += suf
        parts.append(suf)
        prev = m
    return acc, parts


# ------------------------------------------------------------------ analysis


@dataclass
class Parse:
    word: str                  # surface as written (lowercase)
    stem: str                  # lexicon stem
    pos: str
    morphemes: tuple[str, ...]
    written_affixes: list[str]  # surfaces as written, aligned with morphemes
    correct: str               # regenerated correct word
    correct_affixes: list[str]
    wrong_order: bool = False
    open_vocab: bool = False   # stem guessed (not from the lexicon)

    @property
    def is_correct(self) -> bool:
        return self.word == self.correct and not self.wrong_order


@lru_cache(maxsize=1)
def _compiled() -> dict[tuple[str, ...], re.Pattern]:
    pats = {}
    for seq in NOUN_SEQS + WRONG_ORDER_SEQS + VERB_SEQS:
        pats[seq] = re.compile("".join(f"({PERMISSIVE[m]})" for m in seq) + "$")
    return pats


@lru_cache(maxsize=1)
def _prefix_index() -> dict[str, list[tuple[str, str]]]:
    """surface stem variant → [(stem, pos)] incl. voiced variants (китеб-, таб-) and irregular plurals."""
    idx: dict[str, list[tuple[str, str]]] = {}
    for stem, poses in LEXICON.items():
        for pos in poses:
            if pos not in ("N", "V"):
                continue
            idx.setdefault(stem, []).append((stem, pos))
            if _voicing_applies(stem, pos):
                idx.setdefault(_voice_final(stem), []).append((stem, pos))
    return idx


def analyze(word: str, *, open_vocab: bool = False) -> list[Parse]:
    """All parses of ``word`` as stem + affix chain (permissive)."""
    w = word.lower()
    idx = _prefix_index()
    pats = _compiled()
    out: list[Parse] = []
    candidates: list[tuple[str, str, str]] = []  # (surface prefix, stem, pos)
    for k in range(len(w), 1, -1):
        pref = w[:k]
        for stem, pos in idx.get(pref, []):
            candidates.append((pref, stem, pos))
        if open_vocab and k >= 2 and any(c in VOWELS for c in pref) and pref not in idx:
            candidates.append((pref, pref, "N?"))
    for irr_stem, irr in IRREGULAR_PLURAL.items():
        if w.startswith(irr):
            candidates.append((irr[: len(irr_stem) - 1], irr_stem, "N"))  # "балд" + "ар..."

    for pref, stem, pos in candidates:
        rest = w[len(pref):]
        if rest == "":
            if pref == stem:
                out.append(Parse(w, stem, pos.rstrip("?"), (), [], stem, [], open_vocab=pos.endswith("?")))
            continue
        base_pos = "V" if pos == "V" else "N"
        if pos == "N" and stem in IRREGULAR_PLURAL and pref != stem:
            seqs = [s for s in NOUN_SEQS if s[0] == "PL"]
        else:
            seqs = VERB_SEQS if base_pos == "V" else NOUN_SEQS + WRONG_ORDER_SEQS
        for seq in seqs:
            m = pats[seq].match(rest)
            if not m:
                continue
            written = list(m.groups())
            wrong_order = seq in WRONG_ORDER_SEQS
            fixed_seq = seq
            if wrong_order:
                fixed_seq = ("PL", seq[0]) + seq[2:]
            correct, correct_aff = generate(stem, fixed_seq, base_pos)
            out.append(Parse(w, stem, pos.rstrip("?"), seq, written, correct, correct_aff, wrong_order,
                             open_vocab=pos.endswith("?")))
    return out


def best_parse(word: str, *, open_vocab: bool = False) -> Parse | None:
    parses = analyze(word, open_vocab=open_vocab)
    if not parses:
        return None
    exact = [p for p in parses if p.is_correct]
    if exact:
        # longest stem, fewest morphemes
        return max(exact, key=lambda p: (not p.open_vocab, bool(p.morphemes), len(p.stem), -len(p.morphemes)))
    return min(parses, key=lambda p: (p.open_vocab, _edit_distance(p.word, p.correct), -len(p.stem),
                                      len(p.morphemes)))


def is_known_form(word: str) -> bool:
    w = word.lower()
    if w in LEXICON:
        return True
    return any(p.is_correct for p in analyze(w))


def _edit_distance(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


edit_distance = _edit_distance


# ------------------------------------------------------------------ Apertium (optional)


class ApertiumAnalyzer:
    """Wraps ``apertium -d <dir> kir-morph`` (or ``lt-proc kir.automorf.bin``).

    ``known(word)`` is True when the analyzer returns at least one analysis
    (no leading ``*`` = unknown marker).
    """

    def __init__(self, data_dir: str | None = None, mode: str = "kir-morph"):
        self.cmd = None
        if shutil.which("apertium"):
            self.cmd = ["apertium"] + (["-d", data_dir] if data_dir else []) + [mode]
        self._cache: dict[str, bool] = {}

    @property
    def available(self) -> bool:
        return self.cmd is not None

    def known(self, word: str) -> bool | None:
        if not self.cmd:
            return None
        if word in self._cache:
            return self._cache[word]
        try:
            res = subprocess.run(self.cmd, input=word, capture_output=True, text=True, timeout=5)
            ok = res.returncode == 0 and "/*" not in res.stdout and res.stdout.strip() != ""
        except Exception:
            return None
        self._cache[word] = ok
        return ok
