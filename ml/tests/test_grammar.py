import random

import pytest

from suylo_ml.errors import TextError
from suylo_ml.grammar.checker import GrammarChecker, ModelUnavailable, WordValidator, apply_edits
from suylo_ml.grammar.edits import classify_edit, extract_edits
from suylo_ml.grammar.morph import generate
from suylo_ml.grammar.neural import DictCorrector
from suylo_ml.grammar.rules import check
from suylo_ml.grammar.synth import ErrorGenerator, corrupt_word
from suylo_ml.grammar.types import GrammarError
from suylo_ml.metrics import gec_prf


@pytest.mark.parametrize("stem,seq,expected", [
    ("үй", ("PL",), "үйлөр"),
    ("китеп", ("PL",), "китептер"),
    ("кыз", ("PL",), "кыздар"),
    ("тоо", ("PL",), "тоолор"),
    ("бала", ("PL",), "балдар"),
    ("үй", ("DAT",), "үйгө"),
    ("мектеп", ("DAT",), "мектепке"),
    ("үй", ("LOC",), "үйдө"),
    ("китеп", ("LOC",), "китепте"),
    ("бала", ("GEN",), "баланын"),
    ("үй", ("ACC",), "үйдү"),
    ("китеп", ("P1SG",), "китебим"),
    ("үй", ("P1SG",), "үйүм"),
    ("бала", ("P1SG",), "балам"),
    ("үй", ("P3", "DAT"), "үйүнө"),
    ("үй", ("PL", "P1SG"), "үйлөрүм"),
    ("китеп", ("PL", "P1SG", "ACC"), "китептеримди"),
    ("шаар", ("ABL",), "шаардан"),
])
def test_noun_generation(stem, seq, expected):
    assert generate(stem, seq, "N")[0] == expected


@pytest.mark.parametrize("stem,seq,expected", [
    ("бар", ("PRS", "V1SG"), "барам"),
    ("жаша", ("PRS", "V1SG"), "жашайм"),
    ("көр", ("PRS", "V1PL"), "көрөбүз"),
    ("кел", ("PRS", "V2PL"), "келесиңер"),
    ("тап", ("PRS", "V1SG"), "табам"),
    ("бар", ("PST", "PST1SG"), "бардым"),
    ("ич", ("PST", "PST1SG"), "ичтим"),
    ("оку", ("PST", "PST3"), "окуду"),
    ("кел", ("PST", "PST1PL"), "келдик"),
])
def test_verb_generation(stem, seq, expected):
    assert generate(stem, seq, "V")[0] == expected


@pytest.mark.parametrize("sentence,original,suggestion,etype", [
    ("Менин үйлар чоң", "үйлар", "үйлөр", "vowel_harmony"),
    ("китепдер", "китепдер", "китептер", "consonant_assimilation"),
    ("Мен мектепте барам", "мектепте", "мектепке", "case"),
    ("Мен шаарга жашайм", "шаарга", "шаарда", "case"),
    ("коп китеп", "коп", "көп", "orthography"),
    ("үйүмдөр", "үйүмдөр", "үйлөрүм", "affix_order"),
    ("Менге китеп бер", "Менге", "Мага", "case"),
    ("Мен китепи окудум", "китепи", "китеби", "orthography"),
    ("Көздар", "Көздар", "Көздөр", "vowel_harmony"),
])
def test_rules_find_error(sentence, original, suggestion, etype):
    errs = check(sentence)
    assert len(errs) == 1, errs
    e = errs[0]
    assert (e.original, e.suggestion, e.type, e.source) == (original, suggestion, etype, "rules")
    assert sentence[e.start:e.end] == original
    assert e.explanation and e.explanation_ky


def test_example_from_spec_explanation():
    e = check("Менин үйлар чоң")[0]
    assert (e.start, e.end) == (6, 11)
    assert "-лөр" in e.explanation and "ү" in e.explanation


@pytest.mark.parametrize("sentence", [
    "Мен үйдө жашайм", "Менин үйлөрүм чоң", "Биз китептерди окуйбуз", "Ал кечээ келди",
    "Мен балдарды көрдүм", "Сен эмне жазасың?", "Силер кайда барасыңар?", "Мектепке барабыз",
    "Ал университетте окуйт", "Булуттар", "Досум келди", "Кыздардын китептери", "Жүрөгүм",
])
def test_rules_no_false_positives(sentence):
    assert check(sentence) == []


def test_extract_edits_offsets():
    edits = extract_edits("Менин үйлар чоң", "Менин үйлөр чоң")
    assert len(edits) == 1
    e = edits[0]
    assert (e.start, e.end, e.original, e.suggestion) == (6, 11, "үйлар", "үйлөр")


def test_classify_neural_edit():
    e = classify_edit(GrammarError(0, 3, "коп", "көп", "other", "neural"))
    assert e.type == "orthography"
    e = classify_edit(GrammarError(0, 5, "үйлар", "үйлөр", "other", "neural"))
    assert e.type == "vowel_harmony"


def test_checker_modes():
    neural = DictCorrector({"Менин үйлар коп": "Менин үйлөр көп", "Мен кечээ келдим": "Мен кечээ келдим"})
    gc = GrammarChecker(neural=neural, validator=WordValidator(apertium=_NoApertium()))
    r = gc.check("Менин үйлар коп", "rules")
    assert r["corrected"] == "Менин үйлөр көп" and {e["source"] for e in r["errors"]} == {"rules"}
    n = gc.check("Менин үйлар коп", "neural")
    assert n["corrected"] == "Менин үйлөр көп" and {e["source"] for e in n["errors"]} == {"neural"}
    h = gc.check("Менин үйлар коп", "hybrid")
    assert len(h["errors"]) == 2 and all(e["source"] == "rules" for e in h["errors"])


def test_hybrid_rejects_invalid_neural_fix():
    neural = DictCorrector({"Мен китеп окудум": "Мен китепзз окудум"})
    gc = GrammarChecker(neural=neural, validator=WordValidator(apertium=_NoApertium()))
    assert gc.check("Мен китеп окудум", "hybrid")["errors"] == []


def test_checker_validation():
    gc = GrammarChecker()
    with pytest.raises(TextError):
        gc.check("", "rules")
    with pytest.raises(TextError):
        gc.check("а" * 301, "rules")
    with pytest.raises(ModelUnavailable):
        gc.check("Мен", "neural")
    assert gc.check("Мен үйга барам", "hybrid")["notes"] == ["neural_unavailable"]


def test_apply_edits():
    e = GrammarError(6, 11, "үйлар", "үйлөр", "vowel_harmony", "rules")
    assert apply_edits("Менин үйлар чоң", [e]) == "Менин үйлөр чоң"


def test_corrupt_word_types():
    rng = random.Random(0)
    assert corrupt_word("көп", "orthography", rng) == "коп"
    noisy = corrupt_word("үйлөр", "vowel_harmony", rng)
    assert noisy and noisy != "үйлөр" and noisy.startswith("үйл")
    noisy = corrupt_word("китептер", "consonant_assimilation", rng)
    assert noisy in ("китепдер", "китеплер")
    assert corrupt_word("үйлөрүм", "affix_order", rng) == "үйүмдөр"
    assert corrupt_word("үйүм", "missing_possessive", rng) == "үй"


def test_generator_roundtrip_is_detectable():
    gen = ErrorGenerator(seed=3, p_clean=0.0)
    rows = list(gen.run(["Менин үйлөрүм чоң", "Биз мектепке барабыз", "Көп китептер бар"] * 5))
    assert any(r["edits"] for r in rows)
    for r in rows:
        assert apply_edits(r["src"], [GrammarError(e["start"], e["end"], e["original"], e["suggestion"], e["type"], "gold")
                                       for e in r["edits"]]) == r["tgt"]
        for e in r["edits"]:
            assert r["src"][e["start"]:e["end"]] == e["original"]


def test_gec_prf():
    gold = [{"start": 0, "end": 3, "suggestion": "көп"}, {"start": 4, "end": 9, "suggestion": "үйлөр"}]
    pred = [{"start": 0, "end": 3, "suggestion": "көп"}, {"start": 10, "end": 12, "suggestion": "x"}]
    s = gec_prf(pred, gold)
    assert (s.tp, s.fp, s.fn) == (1, 1, 1)
    assert round(s.f(0.5), 3) == 0.5


class _NoApertium:
    def known(self, word):
        return None
