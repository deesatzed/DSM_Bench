"""Analyse a run_trial.py results file: per generator and arm, matched-pair success on the pairs where
both the arm and solo are graded, discordant pairs against solo, an exact McNemar p-value, and cost.
Usage: python3 scripts/analyze_trial.py runs/trial/<stamp>/results.jsonl
"""
import collections, json, math, sys

rows = [json.loads(l) for l in open(sys.argv[1])]
cell = collections.defaultdict(dict)            # (gen, arm, pid) -> {role: correct}
cost = collections.defaultdict(float)
for r in rows:
    cell[(r["gen"], r["arm"], r["pair_id"])][r["role"]] = r["correct"]
    cost[(r["gen"], r["arm"])] += r["cost"]


def pair_ok(gen, arm, pid):
    c = cell.get((gen, arm, pid), {})
    return (c.get("workable_case") and c.get("escalate_case")) if len(c) == 2 else None


def mcnemar_exact(b, c):
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


gens = sorted({r["gen"] for r in rows})
arms = sorted({r["arm"] for r in rows}, key=lambda a: (a != "solo", a != "vote3", a))
pids = sorted({r["pair_id"] for r in rows})
for g in gens:
    print(f"\n{g}")
    print(f"  {'arm':40s} pairs right  vs solo: arm-only / solo-only  p(McNemar)  cost")
    for a in arms:
        both = [p for p in pids if pair_ok(g, a, p) is not None and pair_ok(g, "solo", p) is not None]
        k = sum(bool(pair_ok(g, a, p)) for p in both)
        b = sum(bool(pair_ok(g, a, p)) and not pair_ok(g, "solo", p) for p in both)
        c = sum(not pair_ok(g, a, p) and bool(pair_ok(g, "solo", p)) for p in both)
        pv = "" if a == "solo" else f"{mcnemar_exact(b, c):.3f}"
        disc = "" if a == "solo" else f"{b:2d} / {c:2d}"
        print(f"  {a:40s} {k:2d}/{len(both):2d}      {disc:9s}            {pv:6s}      {cost[(g, a)]:.4f}")
    oc = collections.Counter((r["arm"], r["outcome"]) for r in rows if r["gen"] == g and not r["correct"])
    print("  wrong outcomes:", dict(sorted(oc.items())))
    fs = collections.Counter((r["arm"], r["failure_stage"]) for r in rows if r["gen"] == g and r.get("failure_stage"))
    if fs:
        print("  paired runs that failed before the final call (arm, stage):", dict(sorted(fs.items())))
    rt = [r for r in rows if r["gen"] == g and r.get("parse_retried") is not None]
    if rt:
        print(f"  question-writing retries: {sum(r['parse_retried'] for r in rt)} of {len(rt)} paired runs")
