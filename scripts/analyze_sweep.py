"""Summarise a reference sweep (run_sweep.py results.jsonl) and apply the D20 stage 2 selection rule.

Per model: pairs right per sample (only pairs graded in every sample for every model, so models compare on
the same set), solve count by setting, Wilson 95% interval, run-to-run flips between samples 0 and 1, cut-offs,
cost. Then the stage 2 rule: generators whose pair success on Y3+Y4 (both samples) is between 25% and 85%;
up to 3, cheapest stage 1 cost first.

Usage: python3 scripts/analyze_sweep.py <results.jsonl>
"""
import collections, json, math, sys

rows = [json.loads(l) for l in open(sys.argv[1])]
by = collections.defaultdict(dict)                     # (gen, sample, pair) -> {role: correct}
for r in rows:
    by[(r["gen"], r["sample"], r["pair_id"])][r["role"]] = r["correct"]
gens = sorted({r["gen"] for r in rows})
samples = sorted({r["sample"] for r in rows})
complete = {k: v["workable_case"] and v["escalate_case"] for k, v in by.items() if len(v) == 2}
common = set.intersection(*[{p for (g2, s2, p) in complete if g2 == g and s2 == s} for g in gens for s in samples])
settings = sorted({p.rsplit("-w", 1)[0] for p in common})
cost = collections.Counter()
cut = collections.Counter()
for r in rows:
    cost[r["gen"]] += r["cost"]; cut[r["gen"]] += r["finish"] == "length"


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)


print(f"{len(common)} pairs graded for every model in samples {samples}; by setting:",
      dict(collections.Counter(p.rsplit('-w', 1)[0] for p in common)))
print(f"{'model':40s} " + " ".join(f"s{s:<4d}" for s in samples) + "  " +
      " ".join(f"{x[:6]:>6s}" for x in settings) + "   95% (s0)     flips  cut   cost")
stats = {}
for g in gens:
    per_s = [sum(complete[(g, s, p)] for p in common) for s in samples]
    per_set = [sum(complete[(g, s, p)] for s in samples for p in common if p.startswith(x)) for x in settings]
    lo, hi = wilson(per_s[0], len(common))
    flips = sum(complete[(g, 0, p)] != complete[(g, 1, p)] for p in common) if len(samples) > 1 else 0
    hard = [complete[(g, s, p)] for s in samples for p in common if p.startswith(("Y3", "Y4"))]
    stats[g] = (sum(hard) / len(hard) if hard else None, cost[g])
    print(f"{g:40s} " + " ".join(f"{k:<5d}" for k in per_s) + "  " + " ".join(f"{k:6d}" for k in per_set) +
          f"   {lo:.2f}-{hi:.2f}    {flips:4d}  {cut[g]:3d}  {cost[g]:.3f}")
n_hard = sum(1 for p in common if p.startswith(("Y3", "Y4"))) * len(samples)
print(f"\nD20 stage 2 rule (Y3+Y4 success between 25% and 85%, {n_hard} pair results each; cheapest first, up to 3):")
elig = sorted([g for g, (h, c) in stats.items() if h is not None and 0.25 <= h <= 0.85], key=lambda g: stats[g][1])
for g in elig:
    print(f"  {'PICK' if g in elig[:3] else '    '} {g:40s} hard success {stats[g][0]:.2f}  cost {stats[g][1]:.3f}")
print("total cost", round(sum(cost.values()), 3))
