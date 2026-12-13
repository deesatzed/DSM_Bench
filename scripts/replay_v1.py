"""Offline replay of funnel v1 (D22): D1 question with an indifference zone and a 25% budget cap.
Same reference sweep as v0 (no other sweep exists), so this is not a held-out test. No API calls.

Usage: python3 scripts/replay_v1.py <sweep results.jsonl> [reps=100]
"""
import collections, json, pathlib, sys
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from pairbench.funnel import Pool, funnel_v1

M, Z, BUDGET_SHARE = 0.05, 0.02, 0.25
rows = [json.loads(l) for l in open(sys.argv[1])]
reps = int(sys.argv[2]) if len(sys.argv) > 2 else 100
cell = collections.defaultdict(dict); cc = collections.defaultdict(list)
for r in rows:
    cell[(r["gen"], r["pair_id"], r["sample"])][r["role"]] = r["correct"]; cc[r["gen"]].append(r["cost"])
results = collections.defaultdict(list)
for (g, p, s), v in cell.items():
    if len(v) == 2:
        results[g].append(int(v["workable_case"] and v["escalate_case"]))
cost = {g: 2 * float(np.mean(c)) for g, c in cc.items()}
truth = {g: float(np.mean(v)) for g, v in results.items()}
bf = sum(map(len, results.values())); bf_cost = sum(cost[g] * len(v) for g, v in results.items())
budget = int(BUDGET_SHARE * bf)
print(f"margin {M}, zone {Z}, budget {budget} evaluations ({BUDGET_SHARE:.0%} of {bf}); {reps} orderings each\n")
print(f"{'current setup':36s} truth  gap   should      right  wrong  undecided  evals(med)  $ (med)  most common")
tot = collections.Counter(); ev_all = []; usd_all = []
for cur in sorted(results, key=lambda g: truth[g]):
    gap = max(t for g, t in truth.items() if g != cur) - truth[cur]
    should = "switch" if gap >= M + Z else "keep" if gap < M - Z else "either"
    c = collections.Counter(); ev = []; usd = []; ans = collections.Counter()
    for i in range(reps):
        rng = np.random.default_rng(7000 + i)
        pool = Pool(results, cost, rng)
        d, arm, p = funnel_v1(pool, rng, current=cur, margin=M, zone=Z, budget=budget)
        ev.append(pool.n_evals); usd.append(pool.spent)
        ans[f"{d} {arm.split('/')[1] if d == 'switch' else ''}".strip()] += 1
        if d == "undecided":
            c["undecided"] += 1
        elif d == "switch":
            c["right" if truth[arm] - truth[cur] >= M - Z else "wrong"] += 1
        else:
            c["right" if gap < M + Z else "wrong"] += 1
    tot.update(c); ev_all += ev; usd_all += usd
    print(f"{cur:36s} {truth[cur]:.3f} {gap:.3f}  {should:10s}  {c['right']:4d}  {c['wrong']:4d}  {c['undecided']:8d}"
          f"    {np.median(ev):7.0f}   {np.median(usd):.3f}   {ans.most_common(1)[0][0]}")
n = sum(tot.values())
print(f"\nall: right {tot['right'] / n:.1%}, wrong {tot['wrong'] / n:.1%}, undecided at budget {tot['undecided'] / n:.1%}; "
      f"median evals {np.median(ev_all):.0f} ({np.median(ev_all) / bf:.1%} of brute force); "
      f"max evals {max(ev_all)}; median $ {np.median(usd_all):.3f} ({np.median(usd_all) / bf_cost:.1%})")
