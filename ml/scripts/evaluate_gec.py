"""F0.5 for rules / neural / hybrid on a JSONL test set (synthetic or real learner sentences).

Input rows: {"src": noisy, "tgt": corrected, "edits": [...] (optional)}. If ``edits`` are
missing (real data annotated as corrected sentences), gold edits are extracted by diff.

    python scripts/evaluate_gec.py data/gec/test.jsonl --model models/gec-byt5-small --out reports/gec.json
"""

from __future__ import annotations

import argparse
import collections
import json
from pathlib import Path

from suylo_ml.grammar.checker import GrammarChecker, WordValidator
from suylo_ml.grammar.edits import extract_edits
from suylo_ml.grammar.neural import load_corrector
from suylo_ml.metrics import PRF, gec_prf


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("test", type=Path)
    ap.add_argument("--model", default=None)
    ap.add_argument("--wordlist", default=None)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    neural = load_corrector(args.model) if args.model else None
    gc = GrammarChecker(neural=neural, validator=WordValidator(args.wordlist))
    modes = ["rules"] + (["neural", "hybrid"] if neural else [])

    rows = [json.loads(l) for l in args.test.read_text(encoding="utf-8").splitlines() if l.strip()]
    if args.limit:
        rows = rows[: args.limit]
    totals = {m: PRF() for m in modes}
    per_type = {m: collections.defaultdict(PRF) for m in modes}
    examples = []
    for r in rows:
        gold = r.get("edits")
        if gold is None:
            gold = [e.to_dict() for e in extract_edits(r["src"], r["tgt"], "gold")]
        for m in modes:
            pred = gc.check(r["src"], m)["errors"]
            s = gec_prf(pred, gold)
            totals[m] = totals[m].add(s)
            for g in gold:
                hit = any(p["start"] == g["start"] and p["end"] == g["end"]
                          and p["suggestion"].lower() == g["suggestion"].lower() for p in pred)
                t = g.get("type", "other")
                per_type[m][t] = per_type[m][t].add(PRF(int(hit), 0, int(not hit)))
            if m == "hybrid" and s.fp and len(examples) < 50:
                examples.append({"src": r["src"], "tgt": r["tgt"], "pred": pred})

    report = {
        "test": str(args.test), "n": len(rows), "model": gc.version,
        "overall": {m: totals[m].as_dict(0.5) for m in modes},
        "recall_by_type": {m: {t: round(v.recall, 4) for t, v in per_type[m].items()} for m in modes},
        "hybrid_false_positive_examples": examples,
    }
    print(json.dumps(report["overall"], ensure_ascii=False, indent=2))
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
