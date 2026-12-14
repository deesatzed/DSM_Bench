"""D26: last attempt. funnel v3 (and v1, v2 for reference) on our sweep and untouched HELM lite tasks.
No API calls. Usage: python3 scripts/replay_d26.py [-v]
"""
import collections, json, pathlib, sys, multiprocessing as mp
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from pairbench.funnel import Pool, PairedPool, funnel_v1, funnel_v2_paired, funnel_v3
import replay_d25 as r25

ROOT = pathlib.Path(__file__).resolve().parent.parent
LITE = ROOT / "data/public/helm_lite"
METRIC = {"mmlu": "exact_match", "med_qa": "exact_match", "legalbench": "quasi_exact_match",
          "math": "math_equiv_chain_of_thought", "gsm": "final_number_exact_match", "commonsense": "exact_match"}


def load_lite(task):
    res = collections.defaultdict(dict)
    for f in sorted(LITE.glob(f"{task}:*.per_instance_stats.json")):
        name = f.name.split(".per_instance_stats")[0]
        model = name.split("model=")[1].split(",")[0]
        subset = ",".join(x for x in name.split(":", 1)[1].split(",") if not x.startswith("model="))
        for e in json.load(open(f)):
            if e.get("perturbation"):
                continue
            for s in e["stats"]:
                if s["name"]["name"] == METRIC[task] and s["name"].get("split") == "test":
                    res[model][(subset, e["instance_id"])] = int(s["mean"] >= 0.5)
    allitems = set().union(*(set(v) for v in res.values())) if res else set()
    res = {m: v for m, v in res.items() if len(v) >= 0.9 * len(allitems)}
    if not res:
        return None
    common = set.intersection(*(set(v) for v in res.values()))
    res = {m: {i: v[i] for i in common} for m, v in res.items()}
    if len(res) < 30 or len(common) < 200:
        print(f"   {task}: not used ({len(res)} models, {len(common)} items)")
        return None
    return res, {m: 1.0 for m in res}


def one(args):
    method, results, cost, cur, seed, budget = args
    rng = np.random.default_rng(seed)
    kw = dict(current=cur, margin=r25.M, zone=r25.Z, delta=r25.DELTA, budget=budget, check_frac=r25.CHECK_FRAC)
    if method == "v1":
        pool = Pool({a: list(v.values()) for a, v in results.items()}, cost, rng)
        d, arm, p = funnel_v1(pool, rng, **kw)
    else:
        pool = PairedPool(results, cost, rng)
        d, arm, p = (funnel_v2_paired if method == "v2" else funnel_v3)(pool, rng, **kw)
    return cur, d, arm, pool.n_evals, pool.spent


def run(name, data, verbose):
    results, cost = data
    truth = {a: float(np.mean(list(v.values()))) for a, v in results.items()}
    bf = sum(len(v) for v in results.values())
    budget = int(r25.SHARE * bf)
    ranked = sorted(results, key=lambda a: truth[a])
    if len(ranked) > 20:
        currents, reps = [ranked[i] for i in np.linspace(0, len(ranked) - 1, 20).round().astype(int)], 30
    else:
        currents, reps = ranked, 100
    print(f"\n== {name}: {len(results)} options, {min(len(v) for v in results.values())} items each, "
          f"brute force {bf}, budget {budget}; {len(currents)} current setups x {reps} orderings", flush=True)
    out = {}
    for method in ("v3", "v2", "v1"):
        jobs = [(method, results, cost, cur, 9000 + i, budget) for cur in currents for i in range(reps)]
        with mp.Pool(12) as ex:
            res = ex.map(one, jobs, chunksize=4)
        tot = collections.Counter(); per = collections.defaultdict(collections.Counter); ev = []
        for cur, d, arm, n, _ in res:
            gap = max(t for a, t in truth.items() if a != cur) - truth[cur]
            k = ("undecided" if d == "undecided" else
                 ("right" if truth[arm] - truth[cur] >= r25.M - r25.Z else "wrong") if d == "switch" else
                 ("right" if gap < r25.M + r25.Z else "wrong"))
            tot[k] += 1; per[cur][k] += 1; ev.append(n)
        N = sum(tot.values())
        r = dict(right=tot["right"] / N, wrong=tot["wrong"] / N, undecided=tot["undecided"] / N,
                 med=float(np.median(ev)), share=float(np.median(ev)) / bf, max=max(ev))
        r["pass"] = r["right"] >= 0.95 and r["wrong"] <= 0.03 and r["undecided"] <= 0.10 and r["share"] <= 0.25
        out[method] = r
        print(f"  {method}: right {r['right']:.1%}  wrong {r['wrong']:.1%}  undecided {r['undecided']:.1%}  "
              f"median evals {r['med']:.0f} ({r['share']:.1%} of brute force)  max {r['max']}  "
              f"-> {'PASS' if r['pass'] else 'fail'}", flush=True)
        if verbose:
            for cur in currents:
                c = per[cur]; gap = max(t for a, t in truth.items() if a != cur) - truth[cur]
                print(f"      {cur[:44]:44s} truth {truth[cur]:.3f} gap {gap:+.3f}  right {c['right']:3d} "
                      f"wrong {c['wrong']:3d} undecided {c['undecided']:3d}")
    return out


if __name__ == "__main__":
    v = "-v" in sys.argv
    allr = {"sweep": run("sweep (ours)", r25.dataset("sweep"), v)}
    used = []
    for t in METRIC:
        data = load_lite(t)
        if data:
            used.append(t); allr[t] = run(f"helm_lite_{t}", data, v)
    passes = sum(allr[t]["v3"]["pass"] for t in used)
    feasible = allr["sweep"]["v3"]["pass"] and passes > len(used) / 2
    print(f"\nD26 verdict: v3 passes our sweep: {allr['sweep']['v3']['pass']}; HELM lite tasks passed "
          f"{passes} of {len(used)} -> {'FEASIBLE' if feasible else 'NOT FEASIBLE'}")
