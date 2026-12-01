"""Latency benchmark (section 14): N requests per module against a running API, reports p50/p95.

    python scripts/benchmark_latency.py --base https://suylo.example.kg --email u@x.kg --password ... \
        --audio samples/men_uydo.webm --n 100

Limits (section 5): pronunciation ≤ 3000 ms for a ≤5 s phrase, grammar ≤ 1000 ms; target: 95% within the limit.
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
from pathlib import Path

import httpx

SENTENCES = ["Менин үйлар чоң", "Мен мектепте барам", "коп китептер бар", "Биз китептерди окуйбуз",
             "Мен шаарга жашайм", "Көздар кара", "Мен үйдө жашайм"]


def pct(vals: list[float], q: float) -> float:
    s = sorted(vals)
    return s[min(len(s) - 1, int(round(q * (len(s) - 1))))]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost")
    ap.add_argument("--email", required=True)
    ap.add_argument("--password", required=True)
    ap.add_argument("--audio", type=Path, required=True)
    ap.add_argument("--text", default="Мен үйдө жашайм")
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--out", type=Path, default=Path("reports/latency.json"))
    args = ap.parse_args()

    c = httpx.Client(base_url=args.base + "/api/v1", timeout=30, verify=True)
    tok = c.post("/auth/login", json={"email": args.email, "password": args.password}).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    audio = args.audio.read_bytes()
    res: dict[str, dict] = {}
    for name, limit, call in [
        ("grammar", 1000, lambda i: c.post("/grammar/check", headers=h,
                                           json={"text": SENTENCES[i % len(SENTENCES)], "mode": "hybrid"})),
        ("pronunciation", 3000, lambda i: c.post("/pronunciation/assess", headers=h, data={"text": args.text},
                                                 files={"audio": (args.audio.name, audio)})),
    ]:
        wall, server = [], []
        for i in range(args.n):
            t0 = time.perf_counter()
            r = call(i)
            wall.append((time.perf_counter() - t0) * 1000)
            if r.status_code == 200:
                server.append(r.json().get("latency_ms", 0))
        res[name] = {"n": args.n, "ok": len(server), "limit_ms": limit,
                     "wall_p50": round(statistics.median(wall)), "wall_p95": round(pct(wall, 0.95)),
                     "server_p95": round(pct(server, 0.95)) if server else None,
                     "share_within_limit": round(sum(w <= limit for w in wall) / len(wall), 3)}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
