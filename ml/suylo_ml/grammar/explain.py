"""Explanation templates (section 8, step 7; G-4). Russian is primary, Kyrgyz is optional (S).

Kyrgyz wording must be reviewed by the language consultant.
"""

from __future__ import annotations

from ..phonology import VOICELESS, VOWELS, last_sound, last_vowel, strip_special
from .morph import MORPHEME_NAMES_RU
from .types import (AFFIX_ORDER, CASE, CONSONANT_ASSIMILATION, ORTHOGRAPHY, OTHER,
                    VOWEL_HARMONY, GrammarError)

CASE_NAMES_KY = {
    "GEN": "илик жөндөмө", "ACC": "табыш жөндөмө", "DAT": "барыш жөндөмө",
    "LOC": "жатыш жөндөмө", "ABL": "чыгыш жөндөмө",
}


def _sound_class(s: str) -> str:
    if s in VOWELS:
        return "гласную"
    if s in VOICELESS:
        return "глухой согласный"
    if s in "лмнңйр":
        return "сонорный согласный"
    return "звонкий согласный"


def explain(err: GrammarError) -> GrammarError:
    """Fill ``explanation`` / ``explanation_ky`` from ``type`` and ``details``."""
    d = err.details
    m = d.get("morpheme")
    name = MORPHEME_NAMES_RU.get(m, "аффикса") if m else "аффикса"
    aff = d.get("expected_affix", "")
    base = d.get("base", "")
    sugg = err.suggestion
    if err.type == VOWEL_HARMONY and base:
        v = last_vowel(base) or ""
        err.explanation = (f"После «{v}» в основе «{base}» аффикс {name} пишется «-{aff}» "
                           f"(сингармонизм: гласная аффикса следует за последней гласной основы).")
        err.explanation_ky = f"Үндүүлөрдүн үндөштүгү: «{base}» сөзүнөн кийин «-{aff}» мүчөсү жазылат."
    elif err.type == CONSONANT_ASSIMILATION and base:
        s = last_sound(base)
        err.explanation = (f"Основа «{base}» оканчивается на {_sound_class(s)} «{s}», поэтому аффикс {name} "
                           f"начинается с «{aff[:1]}»: «-{aff}».")
        err.explanation_ky = f"Үнсүздөрдүн үндөштүгү: «{base}» сөзүнөн кийин «-{aff}» мүчөсү жазылат."
    elif err.type == CASE:
        reason = d.get("reason")
        if reason == "motion_dative":
            err.explanation = (f"С глаголом движения «{d.get('verb')}-» (куда?) нужен дательный падеж: «{sugg}».")
            err.explanation_ky = f"«{d.get('verb')}-» этиши менен барыш жөндөмө колдонулат: «{sugg}»."
        elif reason == "static_locative":
            err.explanation = (f"С глаголом «{d.get('verb')}-» (где?) нужен местный падеж: «{sugg}».")
            err.explanation_ky = f"«{d.get('verb')}-» этиши менен жатыш жөндөмө колдонулат: «{sugg}»."
        elif reason == "pronoun":
            err.explanation = f"Личное местоимение склоняется особо: правильно «{sugg}»."
            err.explanation_ky = f"Ат атооч өзгөчө жөндөлөт: «{sugg}»."
        else:
            err.explanation = f"Здесь нужен аффикс {name} «-{aff}»: «{sugg}»."
            if m in CASE_NAMES_KY:
                err.explanation_ky = f"Бул жерде {CASE_NAMES_KY[m]}: «{sugg}»."
    elif err.type == AFFIX_ORDER:
        err.explanation = (f"Аффикс множественного числа ставится перед аффиксом принадлежности: «{sugg}».")
        err.explanation_ky = f"Көптүк мүчө таандык мүчөдөн мурун жазылат: «{sugg}»."
    elif err.type == ORTHOGRAPHY:
        if d.get("reason") == "voicing":
            err.explanation = (f"Перед гласной конечные «п», «к» основы озвончаются в «б», «г»: «{sugg}».")
            err.explanation_ky = f"Үндүүдөн мурун «п», «к» → «б», «г»: «{sugg}»."
        else:
            letters = sorted({c for c, p in zip(sugg.lower(), strip_special(sugg.lower())) if c != p})
            shown = ", ".join(letters) if letters else "ө/ү/ң"
            err.explanation = (f"В слове «{sugg}» пишется «{shown}» — в кыргызском это отдельные буквы и "
                               f"отдельные звуки, их нельзя заменять на «о», «у», «н».")
            err.explanation_ky = f"Туура жазылышы: «{sugg}»."
    elif d.get("reason") == "irregular_plural":
        err.explanation = f"Особая форма множественного числа: «{d.get('stem')}» → «{sugg}»."
        err.explanation_ky = f"Көптүк сандын өзгөчө формасы: «{sugg}»."
    else:
        err.type = OTHER if err.type not in (VOWEL_HARMONY, CONSONANT_ASSIMILATION) else err.type
        err.explanation = f"Возможная ошибка в форме слова. Вариант: «{sugg}»."
        err.explanation_ky = f"Сөздүн формасында ката болушу мүмкүн: «{sugg}»."
    return err
