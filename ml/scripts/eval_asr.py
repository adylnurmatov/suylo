"""Compare acoustic models: CER on FLEURS-ky test (or own manifest) and CPU speed.

    python scripts/eval_asr.py --models aismlv/wav2vec2-large-xlsr-kyrgyz facebook/mms-1b-all:kir models/pron-ctc-ky --n 100

``name:lang`` loads an MMS adapter. Runs on CPU; reports real-time factor (seconds of compute per second of audio).
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from suylo_ml.grammar.morph import edit_distance
from suylo_ml.pronunciation.acoustic import HFCTCModel
from suylo_ml.pronunciation.align import greedy_decode
from suylo_ml.text import normalize


def load_eval(args) -> list[tuple[np.ndarray, str]]:
    if args.manifest:
        from suylo_ml.pronunciation.audio import decode

        root = Path(args.manifest).parent
        rows = [json.loads(l) for l in Path(args.manifest).read_text(encoding="utf-8").splitlines() if l.strip()]
        return [(decode((root / r["audio"]).read_bytes()), r["text"]) for r in rows[: args.n]]
    from datasets import Audio, load_dataset

    ds = load_dataset("google/fleurs", "ky_kg", split="test", trust_remote_code=True)
    ds = ds.cast_column("audio", Audio(sampling_rate=16_000)).select(range(min(args.n, len(ds))))
    return [(np.asarray(r["audio"]["array"], dtype=np.float32), r["transcription"]) for r in ds]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", required=True)
    ap.add_argument("--manifest", default=None)
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--device", default="cpu", help="cpu | cuda")
    ap.add_argument("--out", type=Path, default=Path("reports/asr.json"))
    args = ap.parse_args()

    data = load_eval(args)
    audio_s = sum(len(a) for a, _ in data) / 16_000
    report = {}
    for spec in args.models:
        name, _, lang = spec.partition(":")
        m = HFCTCModel(name, target_lang=lang or None, device=args.device, num_threads=4)
        id2tok = {v: k for k, v in m.vocab.items()}
        errs = chars = 0
        t0 = time.perf_counter()
        for a, ref in data:
            hyp = greedy_decode(m.log_probs(a), id2tok, m.blank_id).replace(m.word_delimiter, " ")
            r = normalize(ref).replace("ё", "е")
            h = normalize(hyp)
            errs += edit_distance(h, r)
            chars += len(r)
        dt = time.perf_counter() - t0
        report[spec] = {"cer": round(errs / max(1, chars), 4), f"rtf_{args.device}": round(dt / audio_s, 3), "n": len(data)}
        print(spec, report[spec], flush=True)
        del m
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
