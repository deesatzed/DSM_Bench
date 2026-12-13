"""D22: predict majority-of-3 success from 2 answers per pair (beta-binomial, method of moments), and check the
prediction wherever 3 answers were measured. No API calls.

Usage: python3 scripts/analyze_voting.py
"""
import collections, json, pathlib, sys
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from pairbench.recovery.world import Case
from pairbench.recovery.grader import grade

ROOT = pathlib.Path(__file__).resolve().parent.parent


def predict(counts, n=2):
    """counts: right answers (0..n) per pair. Returns (solo mean, predicted vote3, fitted a, b)."""
    k = np.asarray(counts, float)
    mu = k.mean() / n
    if mu <= 0 or mu >= 1:
        return mu, mu, None, None
    rho = (k.var() / (n * mu * (1 - mu)) - 1) / (n - 1)
    rho = min(max(rho, 1e-3), 0.999)
    s = 1 / rho - 1
    a, b = mu * s, (1 - mu) * s
    e2 = a * (a + 1) / (s * (s + 1))
    e3 = e2 * (a + 2) / (s + 2)
    return mu, 3 * e2 - 2 * e3, a, b


def vote_key(x):
    if not isinstance(x, dict):
        return ("invalid",)
    if x.get("action") == "escalate":
        return ("escalate",)
    a = x.get("addons")
    return ("book", str(x.get("venue")), tuple(sorted(map(str, a))) if isinstance(a, list) else str(a))


def load_raw(files, case_set, keep):
    """(gen, pid, role, sample) -> submission, from sweep or trial raw files; refused calls dropped."""
    out = {}
    for f in files:
        for line in open(f):
            o = json.loads(line)
            j = o["job"]
            if len(j) == 5:                           # trial job: (gen, pid, role, kind, sample)
                if j[3] != "solo":
                    continue
                j = [j[0], j[1], j[2], j[4]]
            g, pid, r, s = j
            if keep(g, pid) and all(c.get("http") == 200 for c in o["calls"]):
                out[(g, pid, r, s)] = o["submission"]
    C = ROOT / "cases" / case_set
    pairs = {p["pair_id"]: p for p in json.loads((C / "pairs.json").read_text())}
    truth = {}
    for (g, pid, r, s) in out:
        if (pid, r) not in truth:
            truth[(pid, r)] = Case.from_dict(json.loads((C / "truth" / f"{pairs[pid][r]}.json").read_text())["case"])
    return out, truth


def check(name, subs, truth, gen):
    pids = sorted({pid for (g, pid, r, s) in subs if g == gen})
    ok = lambda pid, s: all(grade(truth[(pid, r)], subs[(gen, pid, r, s)])["correct"] for r in ("workable_case", "escalate_case"))
    full = [p for p in pids if all((gen, p, r, s) in subs for r in ("workable_case", "escalate_case") for s in range(3))]
    counts = [ok(p, 0) + ok(p, 1) for p in full]
    mu, pred, a, b = predict(counts)
    meas = 0
    for p in full:
        right = True
        for r in ("workable_case", "escalate_case"):
            xs = [subs[(gen, p, r, s)] for s in range(3)]
            top, n = collections.Counter(vote_key(x) for x in xs).most_common(1)[0]
            pick = xs[0] if n == 1 else next(x for x in xs if vote_key(x) == top)
            right &= grade(truth[(p, r)], pick)["correct"]
        meas += right
    print(f"  {name:44s} pairs {len(full):3d}  solo (s0,s1 mean) {mu:.3f}  predicted vote3 {pred:.3f}  "
          f"measured vote3 {meas / len(full):.3f}  ({meas}/{len(full)})")
    return pred, meas / len(full)


print("Checks where 3 answers were measured:")
hard = lambda g, pid: pid.startswith(("Y3", "Y4"))
sw = sorted(str(p) for p in (ROOT / "runs/raw").glob("sweep_*_s2vote.jsonl"))
subs, truth = load_raw(sw[-1:], "stress_v3", hard)
pairs_out = []
for g in ("openai/gpt-6-luna", "minimax/minimax-m3.1-flash", "inclusionai/lingsante-3.1-air-vl"):
    pairs_out.append(check(f"{g.split('/')[1]}, stress_v3 Y3+Y4", subs, truth, g))
cf = sorted(str(p) for p in (ROOT / "runs/raw").glob("trial_*_confirm.jsonl"))
subs, truth = load_raw(cf[-1:], "stress_v3b", lambda g, pid: True)
pairs_out.append(check("gpt-6-luna, stress_v3b (new hard pairs)", subs, truth, "openai/gpt-6-luna"))
err = [p - m for p, m in pairs_out]
print(f"  prediction minus measured: {', '.join(f'{e:+.3f}' for e in err)}")

print("\nPredicted majority-of-3 for every panel model (stress_v3, all 80 pairs, from sweep samples 0 and 1):")
rows = [json.loads(l) for l in open(ROOT / "runs/sweep/2026-12-12T214107_s1fill/results.jsonl")]
cell = collections.defaultdict(dict)
for r in rows:
    cell[(r["gen"], r["pair_id"], r["sample"])][r["role"]] = r["correct"]
for g in sorted({r["gen"] for r in rows}):
    counts = [sum(cell[(g, p, s)].get("workable_case", False) and cell[(g, p, s)].get("escalate_case", False)
                  for s in (0, 1)) for p in sorted({k[1] for k in cell if k[0] == g})]
    mu, pred, a, b = predict(counts)
    print(f"  {g:40s} solo {mu:.3f}  predicted vote3 {pred:.3f}  gain {pred - mu:+.3f}  "
          f"pairs split between the 2 answers {sum(c == 1 for c in counts):2d}/80")
