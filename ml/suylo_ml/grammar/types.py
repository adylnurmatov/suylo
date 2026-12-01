from __future__ import annotations

from dataclasses import asdict, dataclass, field

# G-3 error taxonomy
VOWEL_HARMONY = "vowel_harmony"
CONSONANT_ASSIMILATION = "consonant_assimilation"
AFFIX_ORDER = "affix_order"
CASE = "case"
ORTHOGRAPHY = "orthography"
OTHER = "other"

ERROR_TYPES = (VOWEL_HARMONY, CONSONANT_ASSIMILATION, AFFIX_ORDER, CASE, ORTHOGRAPHY, OTHER)

ERROR_TYPE_NAMES_RU = {
    VOWEL_HARMONY: "Сингармонизм (гласная аффикса)",
    CONSONANT_ASSIMILATION: "Согласный в начале аффикса",
    AFFIX_ORDER: "Порядок аффиксов",
    CASE: "Падеж",
    ORTHOGRAPHY: "Орфография (ө, ү, ң)",
    OTHER: "Форма слова",
}


@dataclass
class GrammarError:
    start: int
    end: int
    original: str
    suggestion: str
    type: str
    source: str  # rules | neural
    explanation: str = ""
    explanation_ky: str = ""
    details: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        d = asdict(self)
        if not d["explanation_ky"]:
            d.pop("explanation_ky")
        return d

    def overlaps(self, other: "GrammarError") -> bool:
        return self.start < other.end and other.start < self.end
