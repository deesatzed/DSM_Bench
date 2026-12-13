"""Offline replay of funnel v0 against baseline selectors on the reference sweep (D3, D7). No API calls.

Task (D3): find the reference winner. Ground truth = each configuration's pair success over every sweep result.
A recommendation counts as right if it is within EPS of the best configuration's success rate.
Reported per selector over R random orderings: share right, evaluations used (pairs answered), dollars used
(at each configuration's measured cost per pair), against brute force.

Prior for the funnel (D2 step 2, "earlier runs"): the stress_v2 scoring run of 2026-12-10, an earlier and
different case set, on its 3 sound pairs (X3 dropped as faulty, ERROR_LOG 2026-12-11). Each old pair counts as
one pseudo-observation. The funnel is also run with no prior, to show what the prior adds.

Usage: python3 scripts/replay_funnel.py <sweep results.jsonl> [reps=200]
"""
import collections, json, pathlib, sys
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from pairbench.funnel import Pool, brute_force, arm_elimination, ucb_e, funnel

ROOT = pathlib.Path(__file__).resolve().parent.parent
EPS = 0.02
rows = [json.loads(l) for l in open(sys.argv[1])]
reps = int(sys.argv[2]) if len(sys.argv) > 2 else 200
cell = collections.defaultdict(dict)
cost_case = collections.defaultdict(list)
for r in rows:
    cell[(r["gen"], r["pair_id"], r["sample"])][r["role"]] = r["correct"]
    cost_case[r["gen"]].append(r["cost"])
results = collections.defaultdict(list)
for (g, p, s), v in cell.items():
    if len(v) == 2:
        results[g].append(int(v["workable_case"] and v["escalate_case"]))
cost = {g: 2 * float(np.mean(c)) for g, c in cost_case.items()}       # per pair = 2 cases
truth = {g: float(np.mean(v)) for g, v in results.items()}
best = max(truth.values())
good = {g for g, t in truth.items() if t >= best - EPS}

prior = {}
for line in open(ROOT / "runs/score/2026-12-10T151653/score.jsonl"):
    r = json.loads(line)
    if r["model"] in results and r.get("per_pair"):
        ok = [bool((v or {}).get("correct")) for k, v in r["per_pair"].items() if not k.startswith("X3")]
        prior[r["model"]] = (sum(ok), len(ok) - sum(ok))

print(f"{len(results)} configurations, {min(map(len, results.values()))}-{max(map(len, results.values()))} "
      f"results each; best success {best:.3f}; within {EPS}: {sorted(good)}")
bf_evals = sum(map(len, results.values())); bf_cost = sum(cost[g] * len(v) for g, v in results.items())
print(f"brute force: {bf_evals} evaluations, ${bf_cost:.3f}\n")


def run(name, fn, **kw):
    right, ev, usd, picks = 0, [], [], collections.Counter()
    for i in range(reps):
        rng = np.random.default_rng(1000 + i)
        pool = Pool(results, cost, rng)
        pick = fn(pool, rng=rng, **kw)
        right += pick in good; ev.append(pool.n_evals); usd.append(pool.spent); picks[pick] += 1
    ev, usd = np.array(ev), np.array(usd)
    print(f"{name:34s} right {right / reps:5.1%}  evals median {np.median(ev):6.0f} "
          f"({np.median(ev) / bf_evals:5.1%} of brute force)  $ median {np.median(usd):.3f} "
          f"({np.median(usd) / bf_cost:5.1%})  top picks {picks.most_common(2)}")
    return np.median(ev)


ae = run("arm elimination (delta 0.05)", arm_elimination)
run(f"arm elimination, eps {EPS}", arm_elimination, eps=EPS)
fp = run("funnel v0, prior from earlier runs", funnel, prior=prior)
fn = run("funnel v0, no prior", funnel)
for b in sorted({int(fp), 2 * int(fp), 4 * int(fp)}):
    for a_param in (0.5, 2.0, 8.0):
        run(f"UCB-E, budget {b}, a {a_param}", ucb_e, budget=b, a_param=a_param)
