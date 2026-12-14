"""D23 report: per-model pairs right per sample, cost and tokens, DeepSeek 1214 vs 1017 (exact McNemar on
sample 0), and the voting predictors v1 and v2 against measured majority-of-3. No API calls.

Usage: python3 scripts/analyze_d23.py <sweep_dir>
"""
import collections, json, math, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from pairbench.voting import load_raw
import importlib.util

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("v2", ROOT / "scripts" / "analyze_voting_v2.py")
v2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(v2)


def wilson(k, n, z=1.96):
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def mcnemar_exact(b, c):
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def v1_predict(counts, n=2):
    import numpy as np
    k = np.asarray(counts, float); mu = k.mean() / n
    if mu <= 0 or mu >= 1:
        return mu
    rho = min(max((k.var() / (n * mu * (1 - mu)) - 1) / (n - 1), 1e-3), 0.999)
    s = 1 / rho - 1; a = mu * s
    e2 = a * (a + 1) / (s * (s + 1)); e3 = e2 * (a + 2) / (s + 2)
    return 3 * e2 - 2 * e3


d = pathlib.Path(sys.argv[1])
rows = [json.loads(l) for l in open(d / "results.jsonl")]
gens = list(dict.fromkeys(r["gen"] for r in rows))
cell = collections.defaultdict(dict)
for r in rows:
    cell[(r["gen"], r["pair_id"], r["sample"])][r["role"]] = r["correct"]
pids = sorted({r["pair_id"] for r in rows})
pair_ok = lambda g, p, s: cell[(g, p, s)].get("workable_case") is True and cell[(g, p, s)].get("escalate_case") is True
complete = lambda g, p, s: len(cell[(g, p, s)]) == 2

print("Pairs right by sample (of pairs graded in that sample), cost and output tokens per answer:")
for g in gens:
    parts = []
    for s in range(3):
        ps = [p for p in pids if complete(g, p, s)]
        parts.append(f"s{s} {sum(pair_ok(g, p, s) for p in ps)}/{len(ps)}")
    rr = [r for r in rows if r["gen"] == g]
    cost = sum(r["cost"] or 0 for r in rr); toks = [r["tokens_out"] or 0 for r in rr]
    capped = sum(r.get("finish") == "length" for r in rr)
    print(f"  {g:36s} {'  '.join(parts)}  answers {len(rr)}  cost {cost:.4f}  per answer {cost / len(rr):.6f}  "
          f"mean out tokens {sum(toks) / len(toks):.0f}  hit token cap {capped}")

A, B = "deepseek/deepseek-v4.1-flash-1214", "deepseek/deepseek-v4.1-flash-1017"
print(f"\nDeepSeek 1214 vs 1017, matched pairs:")
for s in range(3):
    ps = [p for p in pids if complete(A, p, s) and complete(B, p, s)]
    b = sum(pair_ok(A, p, s) and not pair_ok(B, p, s) for p in ps)
    c = sum(pair_ok(B, p, s) and not pair_ok(A, p, s) for p in ps)
    tag = "  (D23 test)" if s == 0 else ""
    print(f"  sample {s}: pairs {len(ps)}  1214 {sum(pair_ok(A, p, s) for p in ps)}  1017 {sum(pair_ok(B, p, s) for p in ps)}"
          f"  only 1214 right {b}  only 1017 right {c}  exact McNemar p {mcnemar_exact(b, c):.3f}{tag}")

print("\nMajority of 3 (D23 clean test): prediction from samples 0 and 1, measured on samples 0-2")
raws = sorted(str(p) for p in (ROOT / "runs/raw").glob(f"sweep_{d.name}.jsonl"))
subs, truth = load_raw(raws, "stress_v3c", lambda g, pid: True)
res = v2.analyse(subs, truth, gens)
passed = 0
for o in res:
    g = o["gen"]
    full = [p for p in pids if all(complete(g, p, s) for s in range(3))]
    p1 = v1_predict([pair_ok(g, p, 0) + pair_ok(g, p, 1) for p in full])
    lo, hi = wilson(o["meas_n"], o["pairs"])
    ok = lo <= o["pred"] <= hi; passed += ok
    print(f"  {g.split('/')[1]:28s} pairs {o['pairs']:2d}  solo {o['solo']:.3f}  measured vote3 {o['meas']:.3f} "
          f"[{lo:.3f}, {hi:.3f}]  v2 {o['pred']:.3f} ({o['pred'] - o['meas']:+.3f}) {'inside' if ok else 'OUTSIDE'}  "
          f"v1 {p1:.3f} ({p1 - o['meas']:+.3f})  q {o['q']:.2f} (of {o['q_n']})")
print(f"  v2 inside the 95% interval for {passed} of {len(res)} models (pass needs all)")
