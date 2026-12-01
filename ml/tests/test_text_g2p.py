from suylo_ml.g2p import g2p, phone_string
from suylo_ml.phonology import high_vowel, low_vowel
from suylo_ml.text import normalize, normalize_with_map, number_to_words


def test_numbers():
    assert number_to_words(5) == "беш"
    assert number_to_words(25) == "жыйырма беш"
    assert number_to_words(100) == "жүз"
    assert number_to_words(1000) == "миң"
    assert number_to_words(2026) == "эки миң жыйырма алты"
    assert number_to_words(345) == "үч жүз кырк беш"


def test_normalize():
    assert normalize("Мен үйдө жашайм!") == "мен үйдө жашайм"
    assert normalize("Мага 5 алма бер.") == "мага беш алма бер"


def test_normalize_map_points_to_source():
    text = "Ал, 2 үй."
    norm, src = normalize_with_map(text)
    assert norm == "ал эки үй"
    assert text[src[norm.index("ү")]] == "ү"
    assert text[src[norm.index("э")]] == "2"


def test_g2p_plain_letters():
    assert phone_string("Мен үйдө") == "менүйдө"


def test_g2p_iotated():
    assert phone_string("ял") == "йал"
    assert phone_string("юк") == "йук"
    assert phone_string("ёлка") == "йолка"
    assert phone_string("ел") == "йэл"          # word-initial е
    assert phone_string("киев") == "кийэв"      # е after vowel
    assert phone_string("мен") == "мен"         # е after consonant


def test_g2p_indices_and_words():
    ph = g2p("Мен үйдө")
    assert [p.index for p in ph] == [0, 1, 2, 4, 5, 6, 7]
    assert [p.word for p in ph] == [0, 0, 0, 1, 1, 1, 1]
    yo = g2p("яр")
    assert yo[0].index == yo[1].index == 0


def test_harmony():
    assert low_vowel("үй") == "ө" and high_vowel("үй") == "ү"
    assert low_vowel("китеп") == "е" and high_vowel("китеп") == "и"
    assert low_vowel("тоо") == "о" and high_vowel("тоо") == "у"
    assert low_vowel("кыз") == "а" and high_vowel("кыз") == "ы"
    assert low_vowel("булут") == "а" and high_vowel("булут") == "у"
