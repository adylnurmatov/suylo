"""Acoustic models: CTC wav2vec2/MMS (section 7, step 4) and a mock for development.

All models expose the same interface: a character vocabulary, the blank id and a
``log_probs(samples)`` method returning a (frames × vocab) matrix of log-probabilities.
"""

from __future__ import annotations

import hashlib
import os
from typing import Protocol

import numpy as np

FRAME_S = 0.02  # wav2vec2: 320 samples at 16 kHz


class AcousticModel(Protocol):
    name: str
    vocab: dict[str, int]
    blank_id: int
    frame_s: float

    def log_probs(self, samples: np.ndarray) -> np.ndarray: ...


def log_softmax(x: np.ndarray, axis: int = -1) -> np.ndarray:
    m = np.max(x, axis=axis, keepdims=True)
    return x - m - np.log(np.sum(np.exp(x - m), axis=axis, keepdims=True))


class HFCTCModel:
    """Wrapper over a Hugging Face ``Wav2Vec2ForCTC`` checkpoint.

    Defaults to ``aismlv/wav2vec2-large-xlsr-kyrgyz``. Loaded once at server start.
    ``model_id`` may be a local directory produced by ``scripts/finetune_ctc.py``.
    For multilingual MMS checkpoints (``facebook/mms-1b-all``) pass ``target_lang="kir"``
    to load the Kyrgyz adapter and vocabulary.
    """

    frame_s = FRAME_S

    def __init__(self, model_id: str, revision: str | None = None, device: str = "cpu",
                 num_threads: int | None = None, target_lang: str | None = None):
        import torch
        from transformers import AutoProcessor, Wav2Vec2ForCTC

        if num_threads:
            torch.set_num_threads(num_threads)
        self._torch = torch
        self.name = f"{model_id}@{revision or 'main'}" + (f"[{target_lang}]" if target_lang else "")
        kw = {"revision": revision}
        if target_lang:
            self.processor = AutoProcessor.from_pretrained(model_id, target_lang=target_lang, **kw)
            self.model = Wav2Vec2ForCTC.from_pretrained(model_id, target_lang=target_lang,
                                                        ignore_mismatched_sizes=True, **kw)
        else:
            self.processor = AutoProcessor.from_pretrained(model_id, **kw)
            self.model = Wav2Vec2ForCTC.from_pretrained(model_id, **kw)
        self.model = self.model.to(device).eval()
        self.device = device
        tok = self.processor.tokenizer
        self.vocab = {}
        for k, v in tok.get_vocab().items():
            k = k.lower()
            self.vocab.setdefault(k, v)
        # Cyrillic ӊ (U+04CA) is a legacy variant of ң in some training transcripts
        if "ң" not in self.vocab and "ӊ" in self.vocab:
            self.vocab["ң"] = self.vocab["ӊ"]
        self.blank_id = tok.pad_token_id if tok.pad_token_id is not None else 0
        self.word_delimiter = getattr(tok, "word_delimiter_token", "|") or "|"

    def log_probs(self, samples: np.ndarray) -> np.ndarray:
        torch = self._torch
        inputs = self.processor(samples, sampling_rate=16_000, return_tensors="pt")
        with torch.inference_mode():
            logits = self.model(inputs.input_values.to(self.device)).logits[0]
            lp = torch.log_softmax(logits.float(), dim=-1).cpu().numpy()
        return lp


# Alphabet used by the mock model and as the reference alphabet of the module.
KY_ALPHABET = list("абвгдеёжзийклмнңоөпрстуүфхцчшщъыьэюя")


class MockCTCModel:
    """Deterministic stand-in for development and tests (PRON_BACKEND=mock).

    It does not listen: it fabricates an emission matrix in which the *expected*
    phrase is spoken, with per-letter confidence derived from a hash of the audio.
    Useful to exercise the full pipeline and UI without downloading a 1 GB model.
    """

    name = "mock-ctc"
    frame_s = FRAME_S

    def __init__(self) -> None:
        self.vocab = {"<pad>": 0, "|": 1}
        for ch in KY_ALPHABET:
            self.vocab[ch] = len(self.vocab)
        self.blank_id = 0
        self.word_delimiter = "|"
        self.expected: list[int] | None = None

    def set_expected(self, token_ids: list[int]) -> None:
        self.expected = token_ids

    def log_probs(self, samples: np.ndarray) -> np.ndarray:
        n_frames = max(1, int(len(samples) / 16_000 / self.frame_s))
        v = len(self.vocab)
        seed = int(hashlib.sha1(samples[:4000].tobytes()).hexdigest()[:8], 16)
        rng = np.random.default_rng(seed)
        logits = rng.normal(0, 1, size=(n_frames, v))
        logits[:, self.blank_id] += 4
        targets = self.expected or []
        if targets:
            seg = n_frames / (len(targets) + 1)
            confusions = _mock_confusions(self.vocab)
            for i, tid in enumerate(targets):
                a = int((i + 0.5) * seg)
                b = max(a + 1, int((i + 1.2) * seg))
                strength = 9 + rng.normal(0, 1)
                said = tid
                if tid in confusions and rng.random() < 0.25:
                    said = confusions[tid]
                logits[a:b, said] += strength
                if said != tid:
                    logits[a:b, tid] += strength * 0.55
        return log_softmax(logits)


def _mock_confusions(vocab: dict[str, int]) -> dict[int, int]:
    pairs = {"ө": "о", "ү": "у", "ң": "н", "ы": "и", "к": "г", "х": "к"}
    return {vocab[a]: vocab[b] for a, b in pairs.items() if a in vocab and b in vocab}


def load_model(backend: str | None = None) -> AcousticModel:
    backend = backend or os.getenv("PRON_BACKEND", "hf")
    if backend == "mock":
        return MockCTCModel()
    model_id = os.getenv("PRON_MODEL_ID", "aismlv/wav2vec2-large-xlsr-kyrgyz")
    revision = os.getenv("PRON_MODEL_REVISION") or None
    threads = int(os.getenv("PRON_NUM_THREADS", "4"))
    target_lang = os.getenv("PRON_TARGET_LANG") or None
    return HFCTCModel(model_id, revision=revision, num_threads=threads, target_lang=target_lang)
