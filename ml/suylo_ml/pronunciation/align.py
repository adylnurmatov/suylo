"""CTC forced alignment (section 7, step 5) and GOP scoring (step 6).

Pure NumPy Viterbi over the CTC trellis — equivalent to
``torchaudio.functional.forced_align`` and has no torch dependency, so it is
unit-testable on synthetic emission matrices.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

NEG_INF = -1e30


@dataclass
class Segment:
    token: int
    start: int   # first frame (inclusive)
    end: int     # last frame (exclusive)


class AlignmentError(ValueError):
    pass


def forced_align(log_probs: np.ndarray, targets: list[int], blank: int) -> list[Segment]:
    """Viterbi-align ``targets`` to a (T × V) log-prob matrix. Returns one segment per target."""
    T = log_probs.shape[0]
    L = len(targets)
    if L == 0:
        return []
    ext = [blank]
    for t in targets:
        ext += [t, blank]
    S = len(ext)
    ext_arr = np.array(ext)
    # min frames: each label + a blank between repeated labels
    repeats = sum(1 for a, b in zip(targets, targets[1:]) if a == b)
    if T < L + repeats:
        raise AlignmentError(f"too few frames ({T}) for {L} targets")

    # skip transition s-2 → s allowed when ext[s] is not blank and differs from ext[s-2]
    can_skip = np.zeros(S, dtype=bool)
    for s in range(2, S):
        can_skip[s] = ext[s] != blank and ext[s] != ext[s - 2]

    emit = log_probs[:, ext_arr]  # (T, S)
    alpha = np.full(S, NEG_INF)
    alpha[0] = emit[0, 0]
    alpha[1] = emit[0, 1]
    back = np.zeros((T, S), dtype=np.int8)  # 0 stay, 1 from s-1, 2 from s-2

    for t in range(1, T):
        stay = alpha
        prev1 = np.concatenate(([NEG_INF], alpha[:-1]))
        prev2 = np.concatenate(([NEG_INF, NEG_INF], alpha[:-2]))
        prev2 = np.where(can_skip, prev2, NEG_INF)
        stacked = np.stack([stay, prev1, prev2])
        choice = np.argmax(stacked, axis=0)
        best = stacked[choice, np.arange(S)]
        back[t] = choice
        alpha = best + emit[t]

    end_state = S - 1 if alpha[S - 1] >= alpha[S - 2] else S - 2
    if alpha[end_state] <= NEG_INF / 2:
        raise AlignmentError("no valid alignment")

    states = np.empty(T, dtype=np.int64)
    s = end_state
    for t in range(T - 1, -1, -1):
        states[t] = s
        s -= int(back[t, s])

    segments: list[Segment] = []
    for i, tok in enumerate(targets):
        frames = np.where(states == 2 * i + 1)[0]
        if len(frames) == 0:  # cannot happen with a valid path, keep defensive
            raise AlignmentError("label without frames")
        segments.append(Segment(tok, int(frames[0]), int(frames[-1]) + 1))
    return segments


def gop_scores(log_probs: np.ndarray, segments: list[Segment], blank: int,
               ignore: set[int] | None = None) -> list[dict]:
    """Goodness of pronunciation per segment.

    GOP = mean over the segment of [log P(target) − max_{q ≠ target, blank} log P(q)].
    Positive values mean the model prefers the target sound.
    Also returns the strongest competitor and per-token mean log-probs for diagnostics.
    """
    ignore = set(ignore or ()) | {blank}
    V = log_probs.shape[1]
    mask = np.ones(V, dtype=bool)
    for i in ignore:
        if 0 <= i < V:
            mask[i] = False
    out = []
    for seg in segments:
        lp = log_probs[seg.start:seg.end]
        target = lp[:, seg.token]
        comp = lp.copy()
        comp[:, ~mask] = NEG_INF
        comp[:, seg.token] = NEG_INF
        best_comp = comp.max(axis=1)
        gop = float(np.mean(target - best_comp))
        mean_lp = lp.mean(axis=0)
        mean_lp_masked = np.where(mask, mean_lp, NEG_INF)
        mean_lp_masked[seg.token] = NEG_INF
        out.append({
            "gop": gop,
            "target_lp": float(target.mean()),
            "competitor": int(np.argmax(mean_lp_masked)),
            "mean_lp": mean_lp,
        })
    return out


def greedy_decode(log_probs: np.ndarray, id2tok: dict[int, str], blank: int) -> str:
    ids = np.argmax(log_probs, axis=1)
    out: list[str] = []
    prev = -1
    for i in ids:
        if i != prev and i != blank:
            out.append(id2tok.get(int(i), ""))
        prev = i
    return "".join(out)
