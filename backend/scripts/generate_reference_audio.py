"""Generate reference audio with MMS-TTS (Kyrgyz) for phrases that have none.

    docker compose exec api python scripts/generate_reference_audio.py [--model facebook/mms-tts-kir] [--force]

A fine-tuned voice (e.g. Simonlob/TTS_AkylAI_2) can be passed via --model if it is a VITS checkpoint.
Check the model licence before publishing generated audio. Recordings by a native speaker,
uploaded in the admin section, are preferred where available.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
from sqlalchemy import select  # noqa: E402

from app.db import SessionLocal  # noqa: E402
from app.models import Phrase  # noqa: E402
from app.storage import get_storage, reference_audio_key  # noqa: E402
from suylo_ml.pronunciation.audio import resample, to_wav_bytes  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="facebook/mms-tts-kir")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    import torch
    from transformers import AutoTokenizer, VitsModel

    tok = AutoTokenizer.from_pretrained(args.model)
    model = VitsModel.from_pretrained(args.model).eval()
    sr = model.config.sampling_rate
    storage = get_storage()
    with SessionLocal() as db:
        phrases = db.scalars(select(Phrase)).all()
        n = 0
        for p in phrases:
            if p.reference_audio_key and not args.force:
                continue
            inputs = tok(p.text_ky, return_tensors="pt")
            with torch.inference_mode():
                wav = model(**inputs).waveform[0].numpy().astype(np.float32)
            wav = resample(wav, sr, 16_000)
            p.reference_audio_key = storage.save(reference_audio_key(p.id), to_wav_bytes(wav), "audio/wav")
            n += 1
            print(f"{p.id}: {p.text_ky}")
        db.commit()
    print(f"generated {n} files")


if __name__ == "__main__":
    main()
