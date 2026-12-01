"""Grapheme-to-phoneme for Kyrgyz Cyrillic (section 7, step 3).

One letter is one sound, except iotated vowels:
я → й+а, ю → й+у, ё → й+о, е → й+э at word start and after a vowel.
Each phone keeps the index of the letter in the *original* text it came from.
"""

from __future__ import annotations

from dataclasses import dataclass

from .phonology import VOWELS
from .text import normalize_with_map

IOTATED = {"я": "а", "ю": "у", "ё": "о"}
SILENT = set("ьъ")


@dataclass(frozen=True)
class Phone:
    phone: str        # target sound (a single Cyrillic letter in model alphabet)
    letter: str       # source letter in the original text
    index: int        # index of the source letter in the original text
    word: int         # word number (0-based)


def g2p(text: str) -> list[Phone]:
    norm, src = normalize_with_map(text)
    phones: list[Phone] = []
    word = 0
    prev = " "
    for ch, idx in zip(norm, src):
        letter = text[idx].lower() if idx < len(text) else ch
        if ch == " ":
            word += 1
            prev = " "
            continue
        if ch in SILENT:
            prev = ch
            continue
        if ch in IOTATED:
            phones.append(Phone("й", letter, idx, word))
            phones.append(Phone(IOTATED[ch], letter, idx, word))
        elif ch == "е" and (prev == " " or prev in VOWELS):
            phones.append(Phone("й", letter, idx, word))
            phones.append(Phone("э", letter, idx, word))
        else:
            phones.append(Phone(ch, letter, idx, word))
        prev = ch
    return phones


def phone_string(text: str) -> str:
    return "".join(p.phone for p in g2p(text))
