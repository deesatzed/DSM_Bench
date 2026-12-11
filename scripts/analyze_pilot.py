"""Pilot analysis (METHOD_REVIEW.md M3, small version): item quality, model scores with intervals, and
run-to-run stability, from one or two score_models.py runs over the same models and pairs.

Per pair (item):  solve rate; item-rest correlation (does doing well on the other pairs predict this
                  one? low or negative flags a possibly faulty item for human review, never auto-drop).
Per model:        pairs correct with a 95% Wilson interval; invalid and cut-off replies counted apart.
Two runs:         share of (model, pair) results that differ between run A and run B, and the
                  same for the single cases (twins), which is the run-to-run noise.
Usage: python3 scripts/analyze_pilot.py <runA/score.jsonl> [runB/score.jsonl]
"""
import json, math, statistics as st, sys


def load(path):
    return {r["model"]: r for r in map(json.loads, open(path))}


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def corr(a, b):
    if len(set(a)) < 2 or len(set(b)) < 2:
        return float("nan")
    ma, mb = st.mean(a), st.mean(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    return num / math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))


A = load(sys.argv[1])
B = load(sys.argv[2]) if len(sys.argv) > 2 else None
pairs = sorted({p for r in A.values() for p in r["per_pair"]})
full = {m: r for m, r in A.items() if all(r["per_pair"].get(p) for p in pairs)}
print(f"run A: {len(A)} models, {len(full)} graded on all {len(pairs)} pairs; reported cost {sum(r['cost'] for r in A.values()):.4f}")

print("\nITEMS (pair: solve rate, item-rest r, flag)")
for p in pairs:
    item = [int(full[m]["per_pair"][p]["correct"]) for m in full]
    rest = [sum(int(full[m]["per_pair"][q]["correct"]) for q in pairs if q != p) for m in full]
    r = corr(item, rest)
    flag = "REVIEW" if (not math.isnan(r) and r < 0.2) else ""
    print(f"  {p:22s} {sum(item):2d}/{len(item)}  r={r:5.2f} {flag}")

print("\nMODELS (pairs correct, 95% interval; invalid replies; cut off)")
for m, r in sorted(A.items(), key=lambda x: -x[1]["pairs_correct"]):
    g = [v for v in r["per_pair"].values() if v]
    k, n = r["pairs_correct"], len(g)
    lo, hi = wilson(k, n)
    inval = sum(o == "invalid_submission" for v in g for o in v["outcomes"])
    cut = sum(v["cut_off"] for v in g)
    print(f"  {m:42s} {k:2d}/{n:2d}  [{lo:.2f}-{hi:.2f}]  invalid {inval}  cut {cut}  cost {r['cost']:.4f}")

if B:
    same_pair = diff_pair = same_case = diff_case = 0
    for m in A:
        if m not in B:
            continue
        for p in pairs:
            a, b = A[m]["per_pair"].get(p), B[m]["per_pair"].get(p)
            if not a or not b:
                continue
            if a["correct"] == b["correct"]:
                same_pair += 1
            else:
                diff_pair += 1
            for oa, ob in zip(a["outcomes"], b["outcomes"]):
                if oa == ob:
                    same_case += 1
                else:
                    diff_case += 1
    print(f"\nRUN-TO-RUN: pair result differs in {diff_pair} of {same_pair + diff_pair} (model, pair) results; "
          f"case outcome differs in {diff_case} of {same_case + diff_case} cases")
    print(f"run B reported cost {sum(r['cost'] for r in B.values()):.4f}")
    print("\nSCORE A vs B per model")
    for m in sorted(A, key=lambda x: -A[x]["pairs_correct"]):
        if m in B:
            print(f"  {m:42s} {A[m]['pairs_correct']:2d}  {B[m]['pairs_correct']:2d}")
