"""Small empirical evaluation on random instances.

For every instance we measure
  - how long grounding and finding the optimal plan take,
  - for instances without a plan: size of the minimal conflict and the
    time to find it, compared with the size of clingo's first raw core,
  - for instances with a plan: time to answer a few random why-not
    questions, and how many of them turned out to be impossible moves.

Results go to results/evaluation.csv (one row per instance) and
results/summary.md (averages per instance size).

Run from the repository root:
    python scripts/evaluate.py
"""

from __future__ import annotations

import csv
import random
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from logex.explain import minimal_conflict, why_not  # noqa: E402
from logex.generator import random_instance          # noqa: E402
from logex.solver import Solver                      # noqa: E402

SIZES = [(10, 4), (20, 6), (40, 10), (60, 15)]   # (shipments, trucks)
SEEDS = range(10)
SLACKS = [1.0, 1.6]        # tight and comfortable capacity
WHY_NOT_QUESTIONS = 3


def run_one(n_s: int, n_t: int, seed: int, slack: float) -> dict:
    inst = random_instance(n_s, n_t, seed=seed, slack=slack)
    row = {"shipments": n_s, "trucks": n_t, "seed": seed, "slack": slack}

    t0 = time.perf_counter()
    solver = Solver(inst)
    row["ground_s"] = time.perf_counter() - t0

    t0 = time.perf_counter()
    plan = solver.best_plan(solver.base)
    row["plan_s"] = time.perf_counter() - t0
    row["has_plan"] = plan is not None

    if plan is None:
        _, raw_core = solver.check(solver.base)
        t0 = time.perf_counter()
        conflict = minimal_conflict(solver, solver.base)
        row["conflict_s"] = time.perf_counter() - t0
        row["raw_core_size"] = len(set(raw_core))
        row["conflict_size"] = len(conflict)
        row["rules_total"] = len(solver.base)
    else:
        row["optimal"] = plan.optimal
        rng = random.Random(seed)
        times, impossible = [], 0
        for _ in range(WHY_NOT_QUESTIONS):
            s = rng.choice(sorted(inst.shipments))
            others = [t for t in sorted(inst.trucks) if t != plan.assignment[s]]
            if not others:
                continue
            t = rng.choice(others)
            t0 = time.perf_counter()
            answer = why_not(solver, solver.base, plan, s, t)
            times.append(time.perf_counter() - t0)
            impossible += not answer.possible
        row["why_not_s"] = statistics.mean(times) if times else None
        row["why_not_impossible"] = impossible
    return row


def summarise(rows: list[dict]) -> str:
    def mean(values):
        values = [v for v in values if v is not None]
        return statistics.mean(values) if values else float("nan")

    out = ["| shipments x trucks | instances | with plan | plan time (s) | "
           "why-not time (s) | no-plan cases | raw core size | minimal conflict size | "
           "conflict time (s) |",
           "|---|---|---|---|---|---|---|---|---|"]
    for n_s, n_t in SIZES:
        group = [r for r in rows if r["shipments"] == n_s and r["trucks"] == n_t]
        ok = [r for r in group if r["has_plan"]]
        bad = [r for r in group if not r["has_plan"]]
        out.append(
            f"| {n_s} x {n_t} | {len(group)} | {len(ok)} | "
            f"{mean(r['plan_s'] for r in ok):.3f} | "
            f"{mean(r.get('why_not_s') for r in ok):.3f} | {len(bad)} | "
            f"{mean(r['raw_core_size'] for r in bad):.1f} | "
            f"{mean(r['conflict_size'] for r in bad):.1f} | "
            f"{mean(r['conflict_s'] for r in bad):.3f} |")
    return "\n".join(out)


def main() -> None:
    rows = []
    for n_s, n_t in SIZES:
        for slack in SLACKS:
            for seed in SEEDS:
                rows.append(run_one(n_s, n_t, seed, slack))
        print(f"done: {n_s} shipments x {n_t} trucks")

    results = ROOT / "results"
    results.mkdir(exist_ok=True)
    fields = sorted({k for r in rows for k in r})
    with open(results / "evaluation.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    table = summarise(rows)
    (results / "summary.md").write_text(
        "# Evaluation summary\n\n"
        f"{len(SEEDS)} seeds x {len(SLACKS)} capacity levels per size, "
        f"{WHY_NOT_QUESTIONS} random why-not questions per solvable instance.\n\n"
        + table + "\n", encoding="utf-8")
    print()
    print(table)


if __name__ == "__main__":
    main()
