"""D25 (salvage Phase 1): funnel v1 and paired v2 on development and held-out data. No API calls.

Usage: python3 scripts/replay_d25.py [dataset ...]   (default: all)
Datasets: sweep, helm_gpqa, helm_mmlu_pro, helm_omni_math, d21, d23, d24
Output: one summary line per dataset and method; detail per current setup with -v.
"""
import collections, json, pathlib, sys, multiprocessing as mp
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from pairbench.funnel import Pool, PairedPool, funnel_v1, funnel_v2_paired

ROOT = pathlib.Path(__file__).resolve().parent.parent
M, Z, DELTA, SHARE, CHECK_FRAC = 0.05, 0.02, 0.05, 0.25, 0.01
HELM = ROOT / "data/public/helm_capabilities"


def load_sweep_rows(path, key_sample=True):
    rows = [json.loads(l) for l in open(path)]
    cell = collections.defaultdict(dict); cc = collections.defaultdict(list)
    for r in rows:
        cell[(r["gen"], r["pair_id"], r["sample"])][r["role"]] = r["correct"]; cc[r["gen"]].append(r["cost"] or 0)
    res = collections.defaultdict(dict)
    for (g, p, s), v in cell.items():
        if len(v) == 2:
            res[g][(p, s)] = int(v["workable_case"] and v["escalate_case"])
    return dict(res), {g: 2 * float(np.mean(c)) for g, c in cc.items()}


def load_trial(path):
    rows = [json.loads(l) for l in open(path)]
    cell = collections.defaultdict(dict); cost = collections.Counter(); n = collections.Counter()
    for r in rows:
        cell[(r["arm"], r["pair_id"])][r["role"]] = r["correct"]; cost[r["arm"]] += r["cost"] or 0; n[r["arm"]] += 1
    res = collections.defaultdict(dict)
    for (a, p), v in cell.items():
        if len(v) == 2:
            res[a][p] = int(v["workable_case"] and v["escalate_case"])
    return dict(res), {a: 2 * cost[a] / n[a] for a in res}


def load_helm(scenario):
    metric = "omni_math_accuracy" if scenario == "omni_math" else "chain_of_thought_correctness"
    res = {}
    for f in sorted(HELM.glob(f"{scenario}:*.per_instance_stats.json")):
        model = f.name.split("model=")[1].split(",")[0].split(".per_instance")[0]
        r = {}
        for e in json.load(open(f)):
            for s in e["stats"]:
                if s["name"]["name"] == metric and s["name"].get("split") == "test":
                    r[e["instance_id"]] = int(s["mean"] >= 0.5)
        res[model] = r
    common = set.intersection(*(set(v) for v in res.values()))
    res = {m: {i: v[i] for i in common} for m, v in res.items()}
    return res, {m: 1.0 for m in res}


def dataset(name):
    if name == "sweep":
        return load_sweep_rows(ROOT / "runs/sweep/2026-12-12T214107_s1fill/results.jsonl")
    if name.startswith("helm_"):
        return load_helm(name[5:])
    if name == "d21":
        return load_trial(ROOT / "runs/trial/2026-12-13T121136_confirm/results.jsonl")
    if name == "d23":
        return load_sweep_rows(ROOT / "runs/sweep/2026-12-14T090846_d23fill2/results.jsonl")
    if name == "d24":
        return load_trial(ROOT / "runs/trial/2026-12-14T091550_d24/results.jsonl")
    raise KeyError(name)


def one(args):
    method, results, cost, cur, seed, budget = args
    rng = np.random.default_rng(seed)
    if method == "v1":
        pool = Pool({a: list(v.values()) for a, v in results.items()}, cost, rng)
        d, arm, p = funnel_v1(pool, rng, current=cur, margin=M, zone=Z, delta=DELTA, budget=budget,
                              check_frac=CHECK_FRAC)
    else:
        pool = PairedPool(results, cost, rng)
        d, arm, p = funnel_v2_paired(pool, rng, current=cur, margin=M, zone=Z, delta=DELTA, budget=budget,
                                     check_frac=CHECK_FRAC)
    return cur, d, arm, pool.n_evals, pool.spent


def run(name, verbose=False):
    results, cost = dataset(name)
    truth = {a: float(np.mean(list(v.values()))) for a, v in results.items()}
    bf = sum(len(v) for v in results.values()); bf_cost = sum(cost[a] * len(v) for a, v in results.items())
    budget = int(SHARE * bf)
    ranked = sorted(results, key=lambda a: truth[a])
    if name.startswith("helm_"):
        idx = np.linspace(0, len(ranked) - 1, 20).round().astype(int)
        currents, reps = [ranked[i] for i in idx], 30
    else:
        currents, reps = ranked, 100
    n_items = min(len(v) for v in results.values())
    print(f"\n== {name}: {len(results)} options, {n_items}-{max(len(v) for v in results.values())} items each, "
          f"brute force {bf} evaluations, budget {budget}; {len(currents)} current setups x {reps} orderings")
    out = {}
    for method in ("v1", "v2"):
        jobs = [(method, results, cost, cur, 9000 + i, budget) for cur in currents for i in range(reps)]
        with mp.Pool(12) as ex:
            res = ex.map(one, jobs, chunksize=4)
        tot = collections.Counter(); per = collections.defaultdict(collections.Counter); ev = []; usd = []
        for cur, d, arm, n, spent in res:
            gap = max(t for a, t in truth.items() if a != cur) - truth[cur]
            if d == "undecided":
                k = "undecided"
            elif d == "switch":
                k = "right" if truth[arm] - truth[cur] >= M - Z else "wrong"
            else:
                k = "right" if gap < M + Z else "wrong"
            tot[k] += 1; per[cur][k] += 1; ev.append(n); usd.append(spent)
        N = sum(tot.values())
        r = dict(right=tot["right"] / N, wrong=tot["wrong"] / N, undecided=tot["undecided"] / N,
                 med=float(np.median(ev)), share=float(np.median(ev)) / bf, max=max(ev),
                 cost_share=float(np.median(usd)) / bf_cost)
        r["pass"] = r["right"] >= 0.95 and r["wrong"] <= 0.03 and r["undecided"] <= 0.10 and r["share"] <= 0.25
        out[method] = r
        print(f"  {method}: right {r['right']:.1%}  wrong {r['wrong']:.1%}  undecided {r['undecided']:.1%}  "
              f"median evals {r['med']:.0f} ({r['share']:.1%} of brute force; cost {r['cost_share']:.1%})  "
              f"max {r['max']}  -> {'PASS' if r['pass'] else 'fail'}")
        if verbose:
            for cur in currents:
                c = per[cur]; gap = max(t for a, t in truth.items() if a != cur) - truth[cur]
                print(f"      {cur[:44]:44s} truth {truth[cur]:.3f} gap {gap:+.3f}  right {c['right']:3d} "
                      f"wrong {c['wrong']:3d} undecided {c['undecided']:3d}")
    return out


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "-v"]
    names = args or ["sweep", "helm_gpqa", "helm_mmlu_pro", "helm_omni_math", "d21", "d23", "d24"]
    allr = {n: run(n, "-v" in sys.argv) for n in names}
    if {"sweep", "helm_gpqa", "helm_mmlu_pro", "helm_omni_math"} <= set(allr):
        H = ["helm_gpqa", "helm_mmlu_pro", "helm_omni_math"]
        feas = {m: allr["sweep"][m]["pass"] and sum(allr[h][m]["pass"] for h in H) >= 2 for m in ("v1", "v2")}
        v2wins = sum(allr[h]["v2"]["med"] < allr[h]["v1"]["med"] and
                     allr[h]["v2"]["wrong"] <= allr[h]["v1"]["wrong"] + 0.01 for h in H)
        print(f"\nD25 verdict: feasible by v1 {feas['v1']}, by v2 {feas['v2']} -> "
              f"{'FEASIBLE' if any(feas.values()) else 'NOT FEASIBLE'}; v2 replaces v1: {v2wins >= 2} ({v2wins} of 3)")
