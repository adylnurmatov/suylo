"""Kyrgyz phonology helpers shared by G2P, grammar rules and the error generator.

Kyrgyz Cyrillic is close to phonemic. Vowel harmony has two axes:
front/back and rounded/unrounded. Suffix vowels come in two series:

* low (A-series):  а / е / о / ө
* high (I-series): ы / и / у / ү

The variant is selected by the *last vowel of the stem*.
"""

from __future__ import annotations

VOWELS = set("аеёиоөуүыэюя")
BACK_VOWELS = set("аоуыяёю")
FRONT_VOWELS = set("еиөүэ")
ROUNDED_VOWELS = set("оөуүёю")

# Consonant classes (for affix-initial consonant selection).
VOICELESS = set("пткфхсшщчц")
VOICED = set("бвгджз")
SONORANTS = set("лмнң")
# After these the plural and some affixes use л- (like after vowels).
GLIDES_R = set("йр")

SPECIAL_LETTERS = {"ө": "о", "ү": "у", "ң": "н"}

# Iotated vowels: what vowel they contribute to harmony.
_IOTATED_BASE = {"я": "а", "ю": "у", "ё": "о", "е": "е", "э": "е"}


def last_vowel(word: str) -> str | None:
    """Return the last vowel of ``word`` normalized to the 8-vowel system."""
    for ch in reversed(word.lower()):
        if ch in VOWELS:
            return _IOTATED_BASE.get(ch, ch)
    return None


def low_vowel(stem: str) -> str:
    """A-series suffix vowel (а/е/о/ө) after ``stem``.

    Literary norm: а, ы → а; е, и → е; о → о; ө, ү → ө; у → а
    (булуттар, кулдар, уулдар; but тоолор, үйлөр, көздөр).
    The exception for у is a known point to confirm with the language consultant
    (the TZ simplifies it to у → о).
    """
    v = last_vowel(stem)
    if v in ("ө", "ү"):
        return "ө"
    if v == "о":
        return "о"
    if v in ("е", "и", "э"):
        return "е"
    return "а"  # а, ы, у, None


def high_vowel(stem: str) -> str:
    """I-series suffix vowel (ы/и/у/ү) after ``stem``."""
    v = last_vowel(stem)
    if v in ("ө", "ү"):
        return "ү"
    if v in ("о", "у"):
        return "у"
    if v in ("е", "и", "э"):
        return "и"
    return "ы"


def last_sound(word: str) -> str:
    w = word.lower().rstrip("ьъ")
    return w[-1] if w else ""


def ends_with_vowel(word: str) -> bool:
    return last_sound(word) in VOWELS


def is_voiceless_end(word: str) -> bool:
    return last_sound(word) in VOICELESS


def strip_special(word: str) -> str:
    """Replace ө/ү/ң with о/у/н (what a learner on a Russian keyboard types)."""
    return "".join(SPECIAL_LETTERS.get(c, c) for c in word)
