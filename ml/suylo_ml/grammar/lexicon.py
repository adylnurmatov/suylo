"""Seed lexicon of A1–A2 stems.

It drives the high-precision rule layer: affix checks fire only on known stems.
Extend via ``data/lexicon_extra.txt`` (``stem<TAB>pos`` per line) or Apertium.
Entries should be reviewed by the Kyrgyz language consultant.
"""

from __future__ import annotations

from pathlib import Path

NOUNS = """
үй бала ата апа эне ини эже байке агай дос мугалим окуучу студент китеп дептер калем
мектеп шаар айыл көчө жол бөлмө эшик терезе стол орун суу нан чай сүт эт алма тамак
жер тоо көл дарыя асман күн ай жыл апта саат убакыт иш жумуш акча дүкөн базар оорукана
ит мышык ат кой кыз уул эркек аял адам киши кол бут баш көз кулак тил сөз ыр кино оюн
тууган кесип университет сабак тапшырма суроо жооп кат телефон компьютер машина автобус
поезд учак бак гүл дарак кар жамгыр шамал түн кеч эртең өлкө жүрөк көйнөк түс үн
бөлүм класс сүрөт кагаз ысым кийим жумуртка эмгек
""".split()

VERBS = """
бар кел көр жаз оку иште жаша ич же айт бил сүйлө үйрөн тур отур бер ал сат ойно күт
жүр кет жат сүй тап ук түш чык кир сура укта ыйла күл жылма тыңша окут кара
""".split()

ADJECTIVES = """
чоң кичине жакшы жаман жаңы эски көп аз ысык суук сулуу кызыл көк ак кара сары жашыл
узун кыска бийик тез жай бүгүн кечээ эртең азыр ооба жок бар
""".split()

PRONOUNS = {"мен", "сен", "ал", "биз", "силер", "сиз", "алар", "бул", "ошол", "тигил", "ким", "эмне"}

# Plain spellings that are real words themselves — never "correct" them to ө/ү/ң.
BLOCKED_PLAIN = {"кол", "уй", "кор", "тун", "кун", "ок", "кон", "бут", "ун", "кок", "тон", "сон", "мен", "бол"}

IRREGULAR_PLURAL = {"бала": "балдар"}

# Pronoun case forms commonly built "regularly" by learners.
PRONOUN_FIXES = {
    "менге": "мага", "сенге": "сага", "алга": "ага", "алдын": "анын", "алды": None,
    "менди": "мени", "сенди": "сени", "мендин": "менин", "сендин": "сенин",
    "бизге": None, "алардын": None,
}


def _load_extra() -> list[tuple[str, str]]:
    p = Path(__file__).resolve().parents[2] / "data" / "lexicon_extra.txt"
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        stem, _, pos = line.partition("\t")
        out.append((stem.lower(), pos or "N"))
    return out


def build_lexicon() -> dict[str, set[str]]:
    lex: dict[str, set[str]] = {}
    for w in NOUNS:
        if "-" not in w:
            lex.setdefault(w, set()).add("N")
    for w in VERBS:
        lex.setdefault(w, set()).add("V")
    for w in ADJECTIVES:
        lex.setdefault(w, set()).add("A")
    for w in PRONOUNS:
        lex.setdefault(w, set()).add("PRN")
    for w, pos in _load_extra():
        lex.setdefault(w, set()).add(pos)
    return lex


LEXICON = build_lexicon()
