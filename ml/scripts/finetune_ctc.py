"""Fine-tune the Kyrgyz CTC acoustic model (wav2vec2 / XLS-R / MMS) — runs on a GPU (Colab / Kaggle T4).

Data sources (any combination, --data):
  fleurs     google/fleurs "ky_kg" (open, ~3 h of read speech)
  cv         Common Voice Kyrgyz (mozilla-foundation/common_voice_17_0, "ky"; accept the terms on HF and pass --hf-token)
  manifest   own recordings: JSONL {"audio": "path", "text": "..."} — ONLY native speakers (correct pronunciation),
             paths relative to the manifest file (--manifest)

The tokenizer/vocabulary of the base model is kept, so the result drops into the app unchanged:
    PRON_MODEL_ID=/app/models/pron-ctc-ky   (directory with the saved model)

Examples
    # continue training the current model (fastest, ~1–2 h on T4)
    python scripts/finetune_ctc.py --base aismlv/wav2vec2-large-xlsr-kyrgyz --data fleurs,cv --out models/pron-ctc-ky
    # MMS-1B with the Kyrgyz adapter: trains only the adapter (~2 M params), fits a T4
    python scripts/finetune_ctc.py --base facebook/mms-1b-all --target-lang kir --adapter-only --data fleurs,cv \
        --out models/pron-mms-ky --lr 1e-3
"""

from __future__ import annotations

import argparse
import json
import random
import re
from dataclasses import dataclass
from pathlib import Path

from suylo_ml.text import normalize

SR = 16_000


def clean_text(t: str, vocab: set[str]) -> str:
    t = normalize(t).replace("ё", "е")
    t = "".join(c for c in t if c in vocab or c == " ")
    return re.sub(r"\s+", " ", t).strip()


def load_sources(args, vocab: set[str]):
    from datasets import Audio, Dataset, concatenate_datasets, load_dataset

    train, test = [], []

    def prep(ds, text_col):
        ds = ds.cast_column("audio", Audio(sampling_rate=SR))
        ds = ds.map(lambda b: {"text": clean_text(b[text_col], vocab)}, remove_columns=[
            c for c in ds.column_names if c not in ("audio",)])
        return ds.filter(lambda b: 0 < len(b["text"]) <= 300)

    for src in args.data.split(","):
        if src == "fleurs":
            d = load_dataset("google/fleurs", "ky_kg", trust_remote_code=True)
            train += [prep(d["train"], "transcription"), prep(d["validation"], "transcription")]
            test.append(prep(d["test"], "transcription"))
        elif src == "cv":
            d = load_dataset("mozilla-foundation/common_voice_17_0", "ky", token=args.hf_token, trust_remote_code=True)
            train += [prep(d["train"], "sentence"), prep(d["validation"], "sentence")]
            test.append(prep(d["test"], "sentence"))
        elif src == "manifest":
            root = Path(args.manifest).parent
            rows = [json.loads(l) for l in Path(args.manifest).read_text(encoding="utf-8").splitlines() if l.strip()]
            random.Random(0).shuffle(rows)
            n_test = max(1, len(rows) // 10)
            for part, sink in ((rows[n_test:], train), (rows[:n_test], test)):
                ds = Dataset.from_dict({"audio": [str(root / r["audio"]) for r in part],
                                        "sentence": [r["text"] for r in part]})
                sink.append(prep(ds, "sentence"))
        else:
            raise SystemExit(f"unknown data source {src}")
    return concatenate_datasets(train).shuffle(seed=0), concatenate_datasets(test)


@dataclass
class Collator:
    processor: object

    def __call__(self, features):
        inputs = [{"input_values": f["input_values"]} for f in features]
        labels = [{"input_ids": f["labels"]} for f in features]
        batch = self.processor.feature_extractor.pad(inputs, padding=True, return_tensors="pt")
        lab = self.processor.tokenizer.pad(labels, padding=True, return_tensors="pt")
        batch["labels"] = lab["input_ids"].masked_fill(lab.attention_mask.ne(1), -100)
        return batch


def cer(pred: list[str], ref: list[str]) -> float:
    from suylo_ml.grammar.morph import edit_distance

    errs = sum(edit_distance(p, r) for p, r in zip(pred, ref))
    return errs / max(1, sum(len(r) for r in ref))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="aismlv/wav2vec2-large-xlsr-kyrgyz")
    ap.add_argument("--target-lang", default=None, help="MMS adapter language, e.g. kir")
    ap.add_argument("--adapter-only", action="store_true", help="MMS: train only adapter layers")
    ap.add_argument("--data", default="fleurs")
    ap.add_argument("--manifest", default=None)
    ap.add_argument("--hf-token", default=None)
    ap.add_argument("--out", type=Path, default=Path("models/pron-ctc-ky"))
    ap.add_argument("--epochs", type=float, default=10)
    ap.add_argument("--bs", type=int, default=8)
    ap.add_argument("--grad-accum", type=int, default=4)
    ap.add_argument("--lr", type=float, default=3e-5)
    ap.add_argument("--max-seconds", type=float, default=15.0)
    args = ap.parse_args()

    import numpy as np
    import torch
    from transformers import AutoProcessor, Trainer, TrainingArguments, Wav2Vec2ForCTC

    kw = {"target_lang": args.target_lang} if args.target_lang else {}
    processor = AutoProcessor.from_pretrained(args.base, **kw)
    model = Wav2Vec2ForCTC.from_pretrained(
        args.base, ctc_loss_reduction="mean", pad_token_id=processor.tokenizer.pad_token_id,
        layerdrop=0.05, mask_time_prob=0.05, ignore_mismatched_sizes=bool(args.target_lang), **kw)
    model.freeze_feature_encoder()
    if args.adapter_only:
        if not args.target_lang:  # new language: fresh adapter; otherwise keep the pretrained one (e.g. kir)
            model.init_adapter_layers()
        for p in model.parameters():
            p.requires_grad = False
        for p in model._get_adapters().values():
            p.requires_grad = True

    vocab = {k for k in processor.tokenizer.get_vocab() if len(k) == 1}
    delim = getattr(processor.tokenizer, "word_delimiter_token", "|")
    train, test = load_sources(args, vocab)

    def to_features(b):
        a = b["audio"]["array"]
        b["input_values"] = processor.feature_extractor(a, sampling_rate=SR).input_values[0]
        b["labels"] = processor.tokenizer(b["text"]).input_ids
        b["seconds"] = len(a) / SR
        return b

    train = train.map(to_features, remove_columns=["audio"]).filter(lambda b: b["seconds"] <= args.max_seconds)
    test = test.map(to_features, remove_columns=["audio"])
    print(f"train: {len(train)} utt, {sum(train['seconds']) / 3600:.1f} h; test: {len(test)} utt")

    def metrics(pred):
        ids = np.argmax(pred.predictions, axis=-1)
        pred.label_ids[pred.label_ids == -100] = processor.tokenizer.pad_token_id
        tok = processor.tokenizer
        hyp = [s.replace(delim, " ").strip() for s in tok.batch_decode(ids)]
        ref = [s.replace(delim, " ").strip() for s in tok.batch_decode(pred.label_ids, group_tokens=False)]
        return {"cer": cer(hyp, ref)}

    targs = TrainingArguments(
        output_dir=str(args.out / "ckpt"), per_device_train_batch_size=args.bs, per_device_eval_batch_size=args.bs,
        gradient_accumulation_steps=args.grad_accum, learning_rate=args.lr, num_train_epochs=args.epochs,
        warmup_ratio=0.1, fp16=torch.cuda.is_available(), gradient_checkpointing=not args.adapter_only,
        group_by_length=True, length_column_name="seconds", eval_strategy="epoch", save_strategy="epoch",
        save_total_limit=2, load_best_model_at_end=True, metric_for_best_model="cer", greater_is_better=False,
        logging_steps=50, report_to=[],
    )
    trainer = Trainer(model=model, args=targs, train_dataset=train, eval_dataset=test,
                      data_collator=Collator(processor), compute_metrics=metrics)
    before = trainer.evaluate()
    trainer.train()
    after = trainer.evaluate()
    trainer.save_model(str(args.out))
    processor.save_pretrained(str(args.out))
    if args.target_lang:
        from safetensors.torch import save_file

        save_file(model._get_adapters(), str(args.out / f"adapter.{args.target_lang}.safetensors"))
    meta = {"base": args.base, "target_lang": args.target_lang, "data": args.data,
            "cer_before": before.get("eval_cer"), "cer_after": after.get("eval_cer")}
    import shutil

    shutil.rmtree(args.out / "ckpt", ignore_errors=True)  # intermediate checkpoints, ~1–4 GB
    (args.out / "suylo_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
