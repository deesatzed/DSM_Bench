"""Offline replay of the D1 question on the reference sweep: does any configuration beat the developer's
current one by at least MARGIN, and which? Each of the 16 panel models in turn plays the current setup.

Right if: it recommends a configuration truly better than the current one (sweep success higher), or it keeps
the current one when no configuration is truly better by MARGIN. "Missed" = kept although a configuration was
better by MARGIN. "Wrong pick" = recommended a configuration not truly better. No API calls.

Usage: python3 scripts/replay_current.py <sweep results.jsonl> [reps=100] [margin=0.05]
"""
import collections, json, pathlib, sys
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from pairbench.funnel import Pool, funnel_vs_current

rows = [json.loads(l) for l in open(sys.argv[1])]
reps = int(sys.argv[2]) if len(sys.argv) > 2 else 100
MARGIN = float(sys.argv[3]) if len(sys.argv) > 3 else 0.05
cell = collections.defaultdict(dict); cc = collections.defaultdict(list)
for r in rows:
    cell[(r["gen"], r["pair_id"], r["sample"])][r["role"]] = r["correct"]; cc[r["gen"]].append(r["cost"])
results = collections.defaultdict(list)
for (g, p, s), v in cell.items():
    if len(v) == 2:
        results[g].append(int(v["workable_case"] and v["escalate_case"]))
cost = {g: 2 * float(np.mean(c)) for g, c in cc.items()}
truth = {g: float(np.mean(v)) for g, v in results.items()}
bf_evals = sum(map(len, results.values())); bf_cost = sum(cost[g] * len(v) for g, v in results.items())
print(f"margin {MARGIN}; brute force {bf_evals} evaluations, ${bf_cost:.3f}; {reps} orderings per current setup\n")
print(f"{'current setup':36s} truth  should  right  missed  wrong-pick  evals(med)  $ (med)  most common answer")
tot = collections.Counter(); all_ev = []; all_usd = []
for cur in sorted(results, key=lambda g: truth[g]):
    better = max(t for g, t in truth.items() if g != cur) >= truth[cur] + MARGIN
    c = collections.Counter(); ev = []; usd = []; ans = collections.Counter()
    for i in range(reps):
        rng = np.random.default_rng(5000 + i)
        pool = Pool(results, cost, rng)
        rec = funnel_vs_current(pool, rng, current=cur, margin=MARGIN)
        ev.append(pool.n_evals); usd.append(pool.spent); ans[rec or "keep current"] += 1
        if rec is None:
            c["right" if not better else "missed"] += 1
        else:
            c["right" if truth[rec] > truth[cur] else "wrong"] += 1
    tot.update(c); all_ev += ev; all_usd += usd
    print(f"{cur:36s} {truth[cur]:.3f}  {'switch' if better else 'keep':6s}  {c['right']:4d}  {c['missed']:5d}  "
          f"{c['wrong']:8d}    {np.median(ev):7.0f}   {np.median(usd):.3f}   {ans.most_common(1)[0][0]}")
n = sum(tot.values())
print(f"\nall: right {tot['right'] / n:.1%}, missed {tot['missed'] / n:.1%}, wrong pick {tot['wrong'] / n:.1%}; "
      f"median evals {np.median(all_ev):.0f} ({np.median(all_ev) / bf_evals:.1%} of brute force), "
      f"median $ {np.median(all_usd):.3f} ({np.median(all_usd) / bf_cost:.1%})")
