"""Text normalization for Kyrgyz (section 7, step 2)."""

from __future__ import annotations

import re

ONES = ["", "бир", "эки", "үч", "төрт", "беш", "алты", "жети", "сегиз", "тогуз"]
TENS = ["", "он", "жыйырма", "отуз", "кырк", "элүү", "алтымыш", "жетимиш", "сексен", "токсон"]

_PUNCT_RE = re.compile(r"[^\w\s-]", re.UNICODE)
_SPACE_RE = re.compile(r"\s+")
_NUM_RE = re.compile(r"\d+")


def number_to_words(n: int) -> str:
    """Spell a non-negative integer (< 10^9) in Kyrgyz."""
    if n == 0:
        return "нөл"
    if n >= 1_000_000_000:
        raise ValueError("number too large")
    parts: list[str] = []
    millions, rest = divmod(n, 1_000_000)
    thousands, rest = divmod(rest, 1000)
    if millions:
        parts += [_below_thousand(millions), "миллион"]
    if thousands:
        if thousands > 1:
            parts.append(_below_thousand(thousands))
        parts.append("миң")
    if rest:
        parts.append(_below_thousand(rest))
    return " ".join(p for p in parts if p)


def _below_thousand(n: int) -> str:
    hundreds, rest = divmod(n, 100)
    tens, ones = divmod(rest, 10)
    out: list[str] = []
    if hundreds:
        if hundreds > 1:
            out.append(ONES[hundreds])
        out.append("жүз")
    if tens:
        out.append(TENS[tens])
    if ones:
        out.append(ONES[ones])
    return " ".join(out)


def normalize(text: str) -> str:
    """Lowercase, spell out numbers, drop punctuation, collapse whitespace."""
    t = text.lower().replace("ӊ", "ң")
    t = _NUM_RE.sub(lambda m: f" {number_to_words(int(m.group()))} ", t)
    t = _PUNCT_RE.sub(" ", t)
    t = t.replace("-", " ")
    return _SPACE_RE.sub(" ", t).strip()


def normalize_with_map(text: str) -> tuple[str, list[int]]:
    """Normalize while keeping, for each output char, the index of its source char.

    Characters produced by number expansion map to the first digit of the number.
    Needed so that per-letter pronunciation scores point back to the original phrase.
    """
    out: list[str] = []
    src: list[int] = []
    i = 0
    lowered = text.lower().replace("ӊ", "ң")
    while i < len(lowered):
        ch = lowered[i]
        if ch.isdigit():
            j = i
            while j < len(lowered) and lowered[j].isdigit():
                j += 1
            words = number_to_words(int(lowered[i:j]))
            for c in f" {words} ":
                out.append(c)
                src.append(i)
            i = j
            continue
        if ch.isalpha():
            out.append(ch)
        else:
            out.append(" ")
        src.append(i)
        i += 1
    # collapse spaces
    res: list[str] = []
    res_src: list[int] = []
    for c, s in zip(out, src):
        if c == " " and (not res or res[-1] == " "):
            continue
        res.append(c)
        res_src.append(s)
    while res and res[-1] == " ":
        res.pop()
        res_src.pop()
    return "".join(res), res_src
