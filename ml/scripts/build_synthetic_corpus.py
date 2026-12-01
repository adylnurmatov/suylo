"""Build the synthetic GEC corpus from clean Kyrgyz text (e.g. Kyrgyz News Corpus).

Input: a text file (one document or sentence per line) or a directory of .txt files.
Output: JSONL with {"src", "tgt", "edits"}; train/dev/test split; a word list for
the hybrid validator.

    python scripts/build_synthetic_corpus.py data/raw/news --out data/gec --target 300000
"""

from __future__ import annotations

import argparse
import collections
import json
import random
import re
from pathlib import Path

from suylo_ml.grammar.synth import DEFAULT_WEIGHTS, ErrorGenerator, write_jsonl
from suylo_ml.grammar.tokenize import tokenize

SENT_SPLIT = re.compile(r"(?<=[.!?])\s+")
CYRILLIC_KY = re.compile(r"^[А-Яа-яЁёӨөҮүҢң0-9 ,.!?:;\-—–«»\"'()]+$")


def iter_sentences(src: Path):
    files = sorted(src.rglob("*.txt")) if src.is_dir() else [src]
    for f in files:
        with f.open(encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                for s in SENT_SPLIT.split(line.strip()):
                    s = s.strip()
                    n_words = len(s.split())
                    if 3 <= n_words <= 25 and len(s) <= 300 and CYRILLIC_KY.match(s) and re.search("[өүң]", s.lower()):
                        yield s


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("source", type=Path)
    ap.add_argument("--out", type=Path, default=Path("data/gec"))
    ap.add_argument("--target", type=int, default=300_000)
    ap.add_argument("--seed", type=int, default=13)
    ap.add_argument("--weights", type=str, default=None, help="JSON with error type shares")
    ap.add_argument("--dev", type=float, default=0.02)
    ap.add_argument("--test", type=float, default=0.02)
    args = ap.parse_args()

    weights = json.loads(args.weights) if args.weights else DEFAULT_WEIGHTS
    gen = ErrorGenerator(weights=weights, seed=args.seed)
    args.out.mkdir(parents=True, exist_ok=True)

    seen: set[str] = set()
    sentences: list[str] = []
    freq: collections.Counter[str] = collections.Counter()
    for s in iter_sentences(args.source):
        if s in seen:
            continue
        seen.add(s)
        sentences.append(s)
        freq.update(t.lower for t in tokenize(s) if t.is_word)
        if len(sentences) >= args.target:
            break

    rng = random.Random(args.seed)
    rng.shuffle(sentences)
    n_dev, n_test = int(len(sentences) * args.dev), int(len(sentences) * args.test)
    splits = {"dev": sentences[:n_dev], "test": sentences[n_dev:n_dev + n_test],
              "train": sentences[n_dev + n_test:]}
    stats: collections.Counter[str] = collections.Counter()
    for name, sents in splits.items():
        rows = list(gen.run(sents))
        for r in rows:
            stats.update(e["subtype"] for e in r["edits"])
        n = write_jsonl(rows, str(args.out / f"{name}.jsonl"))
        print(f"{name}: {n} pairs")

    # word list (freq ≥ 3) for validating neural corrections in hybrid mode
    words = sorted(w for w, c in freq.items() if c >= 3)
    (args.out / "wordlist.txt").write_text("\n".join(words), encoding="utf-8")
    (args.out / "stats.json").write_text(json.dumps({"errors": stats, "sentences": len(sentences),
                                                    "weights": weights}, ensure_ascii=False, indent=2),
                                         encoding="utf-8")
    print("error types:", dict(stats))


if __name__ == "__main__":
    main()
