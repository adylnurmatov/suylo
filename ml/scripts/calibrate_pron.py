"""Calibrate per-sound thresholds (section 7, step 7) and evaluate against the baseline.

Manifest (JSONL), one recording per line:
    {"audio": "recordings/u03_p017.webm", "text": "Мен үйдө жашайм",
     "speaker_type": "native" | "learner", "split": "calib" | "test",
     "errors": [4, 6]}          # indices of mispronounced letters (teacher annotation)

1. Raw GOP for every letter is computed once (cached).
2. center/scale per sound are fitted on *native* calib recordings (robust z-score).
3. correct/error thresholds per sound are chosen on learner calib recordings to
   maximise F1 (fallback: global thresholds).
4. On the test split: P/R/F1 of the GOP method vs. the word-level baseline.

    python scripts/calibrate_pron.py data/pron/manifest.jsonl --out models/calibration.json --report reports/pron.json
"""

from __future__ import annotations

import argparse
import collections
import json
from pathlib import Path

import numpy as np

from suylo_ml.metrics import PRF, detection_prf
from suylo_ml.pronunciation import PronunciationAssessor, load_model
from suylo_ml.pronunciation.align import forced_align, gop_scores, greedy_decode
from suylo_ml.pronunciation.audio import preprocess
from suylo_ml.pronunciation.baseline import compare_words


def raw_gops(assessor: PronunciationAssessor, audio: bytes, text: str):
    units = assessor.build_units(text)
    checked = preprocess(audio)
    lp = assessor.model.log_probs(checked.samples)
    segs = forced_align(lp, [u.token for u in units], assessor.model.blank_id)
    g = gop_scores(lp, segs, assessor.model.blank_id,
                   ignore={assessor.delim_id} if assessor.delim_id is not None else set())
    per_letter: dict[int, tuple[str, float]] = {}
    for u, gg in zip(units, g):
        if u.letter_index is None:
            continue
        if u.letter_index not in per_letter or gg["gop"] < per_letter[u.letter_index][1]:
            per_letter[u.letter_index] = (u.phone, gg["gop"])
    recognized = greedy_decode(lp, assessor.id2tok, assessor.model.blank_id).replace(assessor.delim or "|", " ")
    return per_letter, recognized


def best_threshold(scores: list[float], labels: list[bool]) -> tuple[float, float]:
    best = (0.0, 40.0)
    for thr in range(5, 96, 1):
        s = PRF()
        for sc, y in zip(scores, labels):
            p = sc < thr
            s.tp += p and y
            s.fp += p and not y
            s.fn += (not p) and y
        if s.f(1) > best[0]:
            best = (s.f(1), float(thr))
    return best


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest", type=Path)
    ap.add_argument("--out", type=Path, default=Path("models/calibration.json"))
    ap.add_argument("--report", type=Path, default=Path("reports/pron.json"))
    ap.add_argument("--min-count", type=int, default=20)
    args = ap.parse_args()

    root = args.manifest.parent
    rows = [json.loads(l) for l in args.manifest.read_text(encoding="utf-8").splitlines() if l.strip()]
    assessor = PronunciationAssessor(load_model())
    data = []
    for r in rows:
        try:
            per_letter, rec = raw_gops(assessor, (root / r["audio"]).read_bytes(), r["text"])
        except Exception as e:  # noqa: BLE001
            print("skip", r["audio"], e)
            continue
        data.append({**r, "gops": per_letter, "recognized": rec})

    # 2. native normalisation
    native = collections.defaultdict(list)
    for d in data:
        if d["speaker_type"] == "native" and d.get("split", "calib") == "calib":
            for _, (ph, g) in d["gops"].items():
                native[ph].append(g)
    allg = [g for v in native.values() for g in v] or [0.0]
    g_center, g_scale = float(np.percentile(allg, 10)), max(float(np.std(allg)) / 2, 0.5)
    cal = {"version": "calib-" + args.manifest.stem, "default": {"center": g_center, "scale": g_scale,
                                                                 "correct": 70.0, "error": 40.0}, "phones": {}}
    for ph, v in native.items():
        if len(v) >= args.min_count:
            cal["phones"][ph] = {"center": float(np.percentile(v, 10)), "scale": max(float(np.std(v)) / 2, 0.5)}
    assessor.cal.update({k: v for k, v in cal.items() if k != "phones"})
    assessor.cal["phones"] = cal["phones"]

    # 3. thresholds on learner calib data
    by_phone = collections.defaultdict(lambda: ([], []))
    all_s, all_y = [], []
    for d in data:
        if d["speaker_type"] != "learner" or d.get("split") != "calib":
            continue
        errs = set(d.get("errors", []))
        for idx, (ph, g) in d["gops"].items():
            sc = assessor._to_score(g, ph)
            by_phone[ph][0].append(sc)
            by_phone[ph][1].append(idx in errs)
            all_s.append(sc)
            all_y.append(idx in errs)
    if all_s:
        _, thr = best_threshold(all_s, all_y)
        cal["default"]["error"] = thr
        cal["default"]["correct"] = min(95.0, thr + 25)
    for ph, (s, y) in by_phone.items():
        if len(s) >= args.min_count and any(y):
            _, thr = best_threshold(s, y)
            cal["phones"].setdefault(ph, {}).update({"error": thr, "correct": min(95.0, thr + 25)})
    assessor.cal = {**assessor.cal, **cal}

    # 4. test: GOP vs baseline
    gop_prf, base_prf = PRF(), PRF()
    for d in data:
        if d.get("split") != "test":
            continue
        gold = {i: (i in set(d.get("errors", []))) for i in d["gops"]}
        pred = {i: assessor._verdict(assessor._to_score(g, ph), ph) == "error" for i, (ph, g) in d["gops"].items()}
        gop_prf = gop_prf.add(detection_prf(pred, gold))
        base = compare_words(d["text"], d["recognized"])
        base_prf = base_prf.add(detection_prf({i: base.get(i, False) for i in gold}, gold))

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(cal, ensure_ascii=False, indent=2), encoding="utf-8")
    report = {"model": assessor.model.name, "n_recordings": len(data),
              "gop": gop_prf.as_dict(), "baseline_word_compare": base_prf.as_dict()}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
