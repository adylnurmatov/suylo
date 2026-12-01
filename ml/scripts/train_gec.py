"""Fine-tune ByT5-small (default) or mT5-small on the synthetic corpus. Runs in Colab/Kaggle (T4 GPU).

    pip install -e ".[models,train]"
    python scripts/train_gec.py --data data/gec --model google/byt5-small --out models/gec-byt5-small
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

PREFIX = "fix: "


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=Path("data/gec"))
    ap.add_argument("--model", default="google/byt5-small")
    ap.add_argument("--out", type=Path, default=Path("models/gec-byt5-small"))
    ap.add_argument("--epochs", type=float, default=2)
    ap.add_argument("--bs", type=int, default=32)
    ap.add_argument("--lr", type=float, default=3e-4)
    ap.add_argument("--max-len", type=int, default=384)
    ap.add_argument("--limit", type=int, default=0, help="debug: limit training pairs")
    args = ap.parse_args()

    from datasets import load_dataset
    from transformers import (AutoModelForSeq2SeqLM, AutoTokenizer, DataCollatorForSeq2Seq,
                              Seq2SeqTrainer, Seq2SeqTrainingArguments)

    ds = load_dataset("json", data_files={"train": str(args.data / "train.jsonl"),
                                          "validation": str(args.data / "dev.jsonl")})
    if args.limit:
        ds["train"] = ds["train"].select(range(min(args.limit, len(ds["train"]))))
    tok = AutoTokenizer.from_pretrained(args.model)
    model = AutoModelForSeq2SeqLM.from_pretrained(args.model)

    def prep(batch):
        enc = tok([PREFIX + s for s in batch["src"]], max_length=args.max_len, truncation=True)
        enc["labels"] = tok(text_target=batch["tgt"], max_length=args.max_len, truncation=True)["input_ids"]
        return enc

    ds = ds.map(prep, batched=True, remove_columns=ds["train"].column_names)
    targs = Seq2SeqTrainingArguments(
        output_dir=str(args.out / "ckpt"), per_device_train_batch_size=args.bs,
        per_device_eval_batch_size=args.bs, learning_rate=args.lr, num_train_epochs=args.epochs,
        eval_strategy="steps", eval_steps=2000, save_steps=2000, save_total_limit=2, logging_steps=200,
        warmup_ratio=0.03, bf16=False, fp16=False, predict_with_generate=False, report_to=[],
        load_best_model_at_end=True, metric_for_best_model="eval_loss",
    )
    trainer = Seq2SeqTrainer(model=model, args=targs, train_dataset=ds["train"], eval_dataset=ds["validation"],
                             data_collator=DataCollatorForSeq2Seq(tok, model=model), tokenizer=tok)
    trainer.train()
    trainer.save_model(str(args.out))
    tok.save_pretrained(str(args.out))
    (args.out / "suylo_meta.json").write_text(json.dumps({"base": args.model, "prefix": PREFIX,
                                                          "epochs": args.epochs}, indent=2))
    print("saved to", args.out)


if __name__ == "__main__":
    main()
