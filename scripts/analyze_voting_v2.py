"""D23: majority-of-3 prediction v2, from 2 answers per case. No API calls.

v1 (D22) worked per pair and assumed a 1-of-3 split always loses. In fact, when the two wrong answers differ,
all three answers differ and the harness keeps sample 0, which is the right one a third of the time.
v2 works per case:
  - p (chance one answer to this case is right) ~ Beta(a, b), fitted per model by method of moments from the
    number right (0, 1, 2) of the 2 answers per case; each case then gets its posterior Beta(a+k, b+2-k).
  - q = share of cases, for this model, where both answers were wrong AND identical (action+venue+add-ons),
    out of cases where both were wrong. Fewer than 5 such cases: q pooled over all models in the same file set.
  - majority-of-3 right for a case: f(p) = 3p^2 - 2p^3 + (1 - q) * p * (1 - p)^2
  - pair right = both cases right: E[f(p_workable)] * E[f(p_escalate)] (twin cases treated as independent).
Predicted score = mean over pairs. Measured = majority of samples 0, 1, 2 (vote_key, ties keep sample 0).

Usage: python3 scripts/analyze_voting_v2.py <case_set> <raw.jsonl>[,raw2...] <gen>[,gen2...] [--setting-prefix Y3,Y4]
"""
import collections, json, pathlib, sys
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from pairbench.recovery.grader import grade
from pairbench.voting import vote_key, load_raw

ROLES = ("workable_case", "escalate_case")


def fit_beta(k, n=2):
    k = np.asarray(k, float)
    mu = k.mean() / n
    if mu <= 0 or mu >= 1:
        return None
    rho = (k.var() / (n * mu * (1 - mu)) - 1) / (n - 1)
    rho = min(max(rho, 1e-3), 0.999)
    s = 1 / rho - 1
    return mu * s, (1 - mu) * s


def moments(a, b):
    s = a + b
    m1 = a / s
    m2 = m1 * (a + 1) / (s + 1)
    m3 = m2 * (a + 2) / (s + 2)
    return m1, m2, m3


def f_expect(a, b, q):
    m1, m2, m3 = moments(a, b)
    return 3 * m2 - 2 * m3 + (1 - q) * (m1 - 2 * m2 + m3)


def analyse(subs, truth, gens, keep_pid=lambda pid: True):
    right = {}       # (gen, pid, role, sample) -> bool
    for key, sub in subs.items():
        g, pid, r, s = key
        right[key] = grade(truth[(pid, r)], sub)["correct"]
    both_wrong = collections.Counter(); agree = collections.Counter()
    for (g, pid, r, s) in subs:
        if s == 0 and (g, pid, r, 1) in subs and not right[(g, pid, r, 0)] and not right[(g, pid, r, 1)]:
            both_wrong[g] += 1
            agree[g] += vote_key(subs[(g, pid, r, 0)]) == vote_key(subs[(g, pid, r, 1)])
    pooled_q = sum(agree.values()) / max(1, sum(both_wrong.values()))
    out = []
    for g in gens:
        pids = sorted({pid for (gg, pid, r, s) in subs if gg == g and keep_pid(pid)})
        full = [p for p in pids if all((g, p, r, s) in subs for r in ROLES for s in range(3))]
        if not full:
            continue
        ks = {(p, r): right[(g, p, r, 0)] + right[(g, p, r, 1)] for p in full for r in ROLES}
        ab = fit_beta(list(ks.values()))
        q = agree[g] / both_wrong[g] if both_wrong[g] >= 5 else pooled_q
        solo = np.mean([right[(g, p, ROLES[0], s)] and right[(g, p, ROLES[1], s)] for p in full for s in (0, 1)])
        if ab is None:
            pred = solo
        else:
            a, b = ab
            pred = np.mean([np.prod([f_expect(a + ks[(p, r)], b + 2 - ks[(p, r)], q) for r in ROLES]) for p in full])
        meas = 0
        for p in full:
            ok = True
            for r in ROLES:
                xs = [subs[(g, p, r, s)] for s in range(3)]
                top, n = collections.Counter(vote_key(x) for x in xs).most_common(1)[0]
                pick = xs[0] if n == 1 else next(x for x in xs if vote_key(x) == top)
                ok &= grade(truth[(p, r)], pick)["correct"]
            meas += ok
        out.append(dict(gen=g, pairs=len(full), solo=solo, pred=pred, meas=meas / len(full), meas_n=meas,
                        q=q, q_n=both_wrong[g]))
    return out


def show(rows, label=""):
    for o in rows:
        print(f"  {label}{o['gen'].split('/')[1]:28s} pairs {o['pairs']:3d}  solo {o['solo']:.3f}  "
              f"predicted vote3 {o['pred']:.3f}  measured {o['meas']:.3f} ({o['meas_n']}/{o['pairs']})  "
              f"error {o['pred'] - o['meas']:+.3f}  q {o['q']:.2f} (of {o['q_n']})")


if __name__ == "__main__":
    args = sys.argv[1:]
    prefix = None
    if "--setting-prefix" in args:
        i = args.index("--setting-prefix"); prefix = tuple(args[i + 1].split(",")); del args[i:i + 2]
    case_set, files, gens = args[0], args[1].split(","), args[2].split(",")
    keep = (lambda g, pid: pid.startswith(prefix)) if prefix else (lambda g, pid: True)
    subs, truth = load_raw(files, case_set, keep)
    show(analyse(subs, truth, gens))
