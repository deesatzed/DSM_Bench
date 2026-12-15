"""D30 analysis. Usage: python scripts/analyze_contam.py <cuad_title dir> <clinc_reworded dir> <banking dir>
Writes runs/contam/report.txt.
"""
from __future__ import annotations
import csv, json, sys
from pathlib import Path
import numpy as np
from scipy.stats import binomtest
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from run_cuad import load as cuad_load  # noqa: E402

NONE = "none_of_these"


def rows(d):
    return [json.loads(l) for l in open(Path(d) / "calls.jsonl")]


def cost(rs):
    return sum(float((r.get("usage") or {}).get("cost") or 0) for r in rs)


def cuad_part(d, L):
    docs, qs, names = cuad_load()
    R = {r["doc"]: r for r in rows(d)}
    ok = [i for i in range(len(docs)) if R.get(i, {}).get("http") == 200
          and all(isinstance(R[i]["answers"].get(f"f{k}"), (int, float)) for k in range(len(names)))]
    full = {}
    for l in open(ROOT / "runs/cuad/2026-12-15T093253_W/report.txt"):
        p = l.split()
        if len(p) >= 4 and p[-3].replace(".", "").isdigit():
            full[" ".join(p[:-4])] = float(p[-2])     # W column
    titles = [docs[i]["title"] for i in range(len(docs))]
    X = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True).fit_transform(titles)
    L.append(f"CUAD title only: {len(ok)} of {len(docs)} answered; measured cost ${cost(rows(d)):.4f}")
    L.append(f"{'flag':36s} {'free(title)':>11s} {'model(title)':>12s} {'model(full text, D29)':>22s}")
    mt, ft, fu = [], [], []
    idx = np.array(ok)
    for k, c in enumerate(names):
        y = np.array([docs[i]["labels"][c] for i in range(len(docs))])
        s = np.zeros(len(y))
        for tr, te in StratifiedKFold(5, shuffle=True, random_state=0).split(X, y):
            s[te] = LogisticRegression(C=10.0, max_iter=3000, class_weight="balanced").fit(X[tr], y[tr]).predict_proba(X[te])[:, 1]
        m = np.array([R[i]["answers"][f"f{k}"] for i in ok])
        a_f, a_m = roc_auc_score(y[idx], s[idx]), roc_auc_score(y[idx], m)
        ft.append(a_f); mt.append(a_m); fu.append(full.get(c, np.nan))
        L.append(f"{c:36s} {a_f:>11.3f} {a_m:>12.3f} {full.get(c, float('nan')):>22.3f}")
    mt, ft = np.array(mt), np.array(ft)
    k = int((mt > ft).sum())
    L.append(f"median AUC: free on titles {np.median(ft):.3f}; model on titles {np.median(mt):.3f}; "
             f"model on full text {np.nanmedian(fu):.3f}")
    L.append(f"model(title) higher than free(title) on {k} of {len(mt)} flags (sign test p={binomtest(k, len(mt)).pvalue:.3f})\n")


def clinc_part(d, L):
    orig = {r["i"]: r for r in rows(ROOT / "runs/clinc_flat/2026-12-15T081835")}
    rew = {r["i"]: r for r in rows(d)}
    def pick(r):
        p = (r.get("answers") or {}).get("q") or (r.get("answer") or {}).get("probabilities") or {}
        if not p:
            return None
        b = max(p, key=p.get); return "oos" if b == NONE else b
    both = [i for i in orig if pick(orig[i]) is not None and i in rew and pick(rew[i]) is not None]
    o = np.array([bool(pick(orig[i]) == orig[i]["truth"]) for i in both], dtype=bool); w = np.array([bool(pick(rew[i]) == rew[i]["truth"]) for i in both], dtype=bool)
    ins = np.array([orig[i]["truth"] != "oos" for i in both])
    b, c = int((o & ~w).sum()), int((~o & w).sum())
    L.append(f"CLINC exact vs reworded (same {len(both)} requests; measured cost ${cost(rows(d)):.4f})")
    L.append(f"  exact:    {o.sum()} right ({o.mean():.1%}); in-scope {o[ins].mean():.1%}; none-of-these caught {o[~ins].mean():.1%}")
    L.append(f"  reworded: {w.sum()} right ({w.mean():.1%}); in-scope {w[ins].mean():.1%}; none-of-these caught {w[~ins].mean():.1%}")
    L.append(f"  right only exact {b}, right only reworded {c}; exact McNemar p={binomtest(b, b + c).pvalue if b + c else 1:.3f}\n")


def banking_part(d, L):
    R = rows(d)
    ok = [r for r in R if r["http"] == 200 and (r.get("answers") or {}).get("q")]
    right = [max(r["answers"]["q"], key=r["answers"]["q"].get) == r["truth"] for r in ok]
    n, k = len(ok), sum(right)
    L.append(f"Banking77 flat 77-option call: {n} of {len(R)} answered; {k} right ({k / n:.1%}); "
             f"free classifier 89.4% (runs/free_baselines.txt); measured cost ${cost(R):.4f}; "
             f"median seconds {np.median([r['seconds'] for r in ok]):.2f}")


if __name__ == "__main__":
    L = []
    cuad_part(sys.argv[1], L); clinc_part(sys.argv[2], L); banking_part(sys.argv[3], L)
    (ROOT / "runs/contam/report.txt").write_text("\n".join(L) + "\n")
    print("\n".join(L))
