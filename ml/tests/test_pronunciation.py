import numpy as np
import pytest

from suylo_ml.errors import AudioError, TextError
from suylo_ml.pronunciation.acoustic import MockCTCModel, log_softmax
from suylo_ml.pronunciation.align import AlignmentError, forced_align, gop_scores, greedy_decode
from suylo_ml.pronunciation.audio import preprocess, to_wav_bytes
from suylo_ml.pronunciation.baseline import compare_words
from suylo_ml.pronunciation.scorer import PronunciationAssessor

SR = 16_000


def speech_like(seconds=1.5, amp=0.3, noise=0.003, seed=0):
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    t = np.arange(n) / SR
    env = np.zeros(n)
    a, b = int(0.2 * SR), n - int(0.2 * SR)
    env[a:b] = 1.0
    sig = amp * env * (np.sin(2 * np.pi * 180 * t) + 0.5 * np.sin(2 * np.pi * 900 * t)) * (1 + 0.3 * np.sin(2 * np.pi * 4 * t))
    return (sig + noise * rng.normal(size=n)).astype(np.float32)


# ---------------- audio checks (P-5)

def test_empty_bytes():
    with pytest.raises(AudioError) as e:
        preprocess(b"")
    assert e.value.code == "audio_empty"


def test_silence():
    with pytest.raises(AudioError) as e:
        preprocess(np.zeros(SR, dtype=np.float32), use_silero=False)
    assert e.value.code == "audio_silent"


def test_too_quiet():
    with pytest.raises(AudioError) as e:
        preprocess(speech_like(amp=0.0004, noise=0.00001), use_silero=False)
    assert e.value.code == "audio_too_quiet"


def test_too_noisy():
    rng = np.random.default_rng(1)
    with pytest.raises(AudioError) as e:
        preprocess((0.3 * rng.normal(size=2 * SR)).astype(np.float32), use_silero=False)
    assert e.value.code in ("audio_too_noisy",)


def test_too_long():
    with pytest.raises(AudioError) as e:
        preprocess(speech_like(seconds=12), use_silero=False)
    assert e.value.code == "audio_too_long"


def test_too_short():
    x = np.zeros(SR, dtype=np.float32)
    x[8000:8800] = 0.3 * np.sin(np.arange(800) / 3)
    with pytest.raises(AudioError) as e:
        preprocess(x, use_silero=False)
    assert e.value.code == "audio_too_short"


def test_ok_and_wav_roundtrip():
    x = speech_like()
    res = preprocess(to_wav_bytes(x), use_silero=False)
    assert 0.5 <= res.duration_s <= 1.5
    assert res.snr_db > 6


def test_corrupted_bytes():
    with pytest.raises(AudioError):
        preprocess(b"RIFF\x00\x00\x00\x00WAVEjunkjunk", use_silero=False)


# ---------------- forced alignment / GOP

def _emissions(path, V=5, blank=0, strength=8.0):
    T = len(path)
    logits = np.zeros((T, V))
    for t, tok in enumerate(path):
        logits[t, tok] += strength
    return log_softmax(logits)


def test_forced_align_simple():
    lp = _emissions([0, 1, 1, 0, 2, 0, 3, 3])
    segs = forced_align(lp, [1, 2, 3], blank=0)
    assert [(s.start, s.end) for s in segs] == [(1, 3), (4, 5), (6, 8)]


def test_forced_align_repeated_label_needs_blank():
    lp = _emissions([1, 0, 1])
    segs = forced_align(lp, [1, 1], blank=0)
    assert [(s.start, s.end) for s in segs] == [(0, 1), (2, 3)]
    with pytest.raises(AlignmentError):
        forced_align(_emissions([1, 1]), [1, 1], blank=0)


def test_gop_detects_substitution():
    # spoken: 1 2 3, expected: 1 4 3 → second segment should get negative GOP, competitor 2
    lp = _emissions([0, 1, 0, 2, 0, 3, 0], V=5)
    segs = forced_align(lp, [1, 4, 3], blank=0)
    g = gop_scores(lp, segs, blank=0)
    assert g[0]["gop"] > 0 and g[2]["gop"] > 0
    assert g[1]["gop"] < 0 and g[1]["competitor"] == 2


def test_greedy_decode():
    lp = _emissions([0, 1, 1, 0, 1, 2])
    assert greedy_decode(lp, {1: "а", 2: "б"}, 0) == "ааб"


# ---------------- full pipeline (mock model)

def test_assess_mock_pipeline():
    a = PronunciationAssessor(MockCTCModel())
    res = a.assess(speech_like(seconds=2.0), "Мен үйдө жашайм", target_sounds=["ү", "ө"]).to_dict()
    assert res["status"] in ("ok", "wrong_phrase")
    if res["status"] == "ok":
        idx = [l["index"] for l in res["letters"]]
        assert idx == [i for i, c in enumerate("Мен үйдө жашайм") if c != " "]
        assert all(0 <= l["score"] <= 100 for l in res["letters"])
        assert all(l["verdict"] in ("correct", "uncertain", "error") for l in res["letters"])
        assert 0 <= res["overall_score"] <= 100


def test_assess_rejects_empty_text():
    a = PronunciationAssessor(MockCTCModel())
    with pytest.raises(TextError):
        a.assess(speech_like(), "  ")
    with pytest.raises(TextError):
        a.assess(speech_like(), "123?!".replace("123", ""))


def test_units_iotated_fallback():
    m = MockCTCModel()
    del m.vocab["я"]
    a = PronunciationAssessor(m)
    units = a.build_units("ая")
    assert [u.phone for u in units] == ["а", "й", "а"]
    assert [u.letter_index for u in units] == [0, 1, 1]


def test_baseline_word_compare():
    flags = compare_words("Мен үйдө жашайм", "мен уйдо жашайм")
    assert flags[0] is False and flags[4] is True and flags[9] is False
