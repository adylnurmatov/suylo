"""Neural layer (section 8, step 4): seq2seq "text with errors → corrected text".

ByT5-small / mT5-small fine-tuned on the synthetic corpus (see ``scripts/train_gec.py``).
The model path is a local directory or HF id; loaded once at start.
"""

from __future__ import annotations

import os
from typing import Protocol


class Corrector(Protocol):
    name: str

    def correct(self, text: str) -> str: ...


class NeuralUnavailable(RuntimeError):
    pass


class Seq2SeqCorrector:
    def __init__(self, model_path: str, max_length: int = 512, num_beams: int = 4, prefix: str = "fix: "):
        import torch
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

        self._torch = torch
        self.name = os.path.basename(model_path.rstrip("/\\")) or model_path
        self.tokenizer = AutoTokenizer.from_pretrained(model_path)
        self.model = AutoModelForSeq2SeqLM.from_pretrained(model_path).eval()
        self.max_length = max_length
        self.num_beams = num_beams
        self.prefix = prefix

    def correct(self, text: str) -> str:
        torch = self._torch
        enc = self.tokenizer(self.prefix + text, return_tensors="pt", truncation=True, max_length=self.max_length)
        with torch.inference_mode():
            out = self.model.generate(**enc, max_length=self.max_length, num_beams=self.num_beams)
        return self.tokenizer.decode(out[0], skip_special_tokens=True).strip()


class DictCorrector:
    """Test double: returns a fixed correction per input."""

    name = "dict"

    def __init__(self, mapping: dict[str, str]):
        self.mapping = mapping

    def correct(self, text: str) -> str:
        return self.mapping.get(text, text)


def load_corrector(path: str | None = None) -> Corrector | None:
    path = path or os.getenv("GEC_MODEL_PATH")
    if not path:
        return None
    if not (os.path.isdir(path) or "/" in path):
        return None
    try:
        return Seq2SeqCorrector(path)
    except Exception:  # model missing or transformers not installed
        return None
