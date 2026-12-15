"""D29 analysis: per-flag ROC AUC for arm W (whole), arm S (split, max over parts) and the free classifier
(5-fold cross-validated, as in free_baselines.py), on the contracts both arms answered in full.

Usage: python scripts/analyze_cuad.py runs/cuad/<time>_W runs/cuad/<time>_S
Writes report.txt and graph.png into the W folder.
"""
from __future__ import annotations
import json, sys
from pathlib import Path
import numpy as np
from scipy.stats import binomtest
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from run_cuad import load, parts  # noqa: E402


def free_scores(texts, labels, names):
    vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2, max_features=200000)
    X = vec.fit_transform(texts)
    out = {}
    for c in names:
        y = np.array(labels[c]); s = np.zeros(len(y))
        for tr, te in StratifiedKFold(5, shuffle=True, random_state=0).split(X, y):
            m = LogisticRegression(C=10.0, max_iter=3000, class_weight="balanced").fit(X[tr], y[tr])
            s[te] = m.predict_proba(X[te])[:, 1]
        out[c] = s
    return out


def read(run):
    """One row per (doc, part): the successful one if any retry succeeded, else the last attempt."""
    best = {}
    for l in open(run / "calls.jsonl"):
        r = json.loads(l); k = (r["doc"], r["part"])
        good = r["http"] == 200 and r["answers"] and all(isinstance(v, (int, float)) for v in r["answers"].values())
        if k not in best or good:
            best[k] = r
    return list(best.values())


def read_all(run):
    return [json.loads(l) for l in open(run / "calls.jsonl")]


def main(wdir: Path, sdir: Path):
    docs, qs, names = load()
    qid = {c: f"f{i}" for i, c in enumerate(names)}
    W, S = read(wdir), read(sdir)
    ok = lambda r: r["http"] == 200 and all(isinstance(v, (int, float)) for v in r["answers"].values()) \
        and len(r["answers"]) == len(names)
    wby = {r["doc"]: r for r in W}
    sby = {}
    for r in S:
        sby.setdefault(r["doc"], []).append(r)
    nparts = {i: len(parts(d["text"])) for i, d in enumerate(docs)}
    w_ok = {i for i, r in wby.items() if ok(r)}
    s_ok = {i for i, rs in sby.items() if len(rs) == nparts[i] and all(ok(r) for r in rs)}
    common = sorted(w_ok & s_ok)
    w_fail = [r for r in W if not ok(r)]
    s_fail = [r for r in S if not ok(r)]
    labels = {c: [d["labels"][c] for d in docs] for c in names}
    free = free_scores([d["text"] for d in docs], labels, names)

    lines = [f"contracts {len(docs)}; W answered {len(w_ok)} (failed {len(w_fail)}: "
             f"{sorted({str(r['http']) for r in w_fail})}); S answered in full {len(s_ok)} "
             f"(failed part calls {len(s_fail)}); compared on {len(common)} contracts both arms answered",
             f"providers: W {sorted({str(r.get('provider')) for r in W})}, S {sorted({str(r.get('provider')) for r in S})}"]
    cost = lambda rs: sum(float((r.get("usage") or {}).get("cost") or 0) for r in rs)
    wc = [cost([wby[i]]) for i in common]; sc = [cost(sby[i]) for i in common]
    ws = [wby[i]["seconds"] for i in common]
    ss_seq = [sum(r["seconds"] for r in sby[i]) for i in common]
    ss_par = [max(r["seconds"] for r in sby[i]) for i in common]
    WA, SA = read_all(wdir), read_all(sdir)
    lines += [f"measured spend incl. retries: W ${cost(WA):.4f} ({len(WA)} calls), S ${cost(SA):.4f} ({len(SA)} calls)",
              f"per contract (compared set): W ${np.mean(wc):.6f}, median {np.median(ws):.2f} s; "
              f"S ${np.mean(sc):.6f}, median {np.median(ss_par):.2f} s with parts side by side "
              f"({np.median(ss_seq):.2f} s one after another)", "",
              f"{'flag':36s} {'flagged':>7s} {'free':>6s} {'W':>6s} {'S':>6s}"]
    idx = np.array(common)
    res = []
    for c in names:
        y = np.array(labels[c])[idx]
        fw = np.array([wby[i]["answers"][qid[c]] for i in common])
        fs = np.array([max(r["answers"][qid[c]] for r in sby[i]) for i in common])
        ff = free[c][idx]
        if 0 < y.sum() < len(y):
            a = (roc_auc_score(y, ff), roc_auc_score(y, fw), roc_auc_score(y, fs))
            res.append((c, int(y.sum()), *a))
            lines.append(f"{c:36s} {int(y.sum()):>7d} {a[0]:>6.3f} {a[1]:>6.3f} {a[2]:>6.3f}")
    F = np.array([r[2] for r in res]); Wa = np.array([r[3] for r in res]); Sa = np.array([r[4] for r in res])

    def cmp(a, b, an, bn):
        k, n = int((a > b).sum()), int((a != b).sum())
        return f"{an} higher than {bn} on {k} of {len(a)} flags (sign test p={binomtest(k, n).pvalue:.3f})"
    lines += ["", f"median AUC: free {np.median(F):.3f}, W {np.median(Wa):.3f}, S {np.median(Sa):.3f}",
              cmp(Wa, F, "W", "free"), cmp(Sa, F, "S", "free"), cmp(Sa, Wa, "S", "W")]

    fig, ax = plt.subplots(figsize=(7, 8))
    order = np.argsort(F)
    yy = np.arange(len(res))
    for arr, lab, mk in ((F, "free classifier", "o"), (Wa, "whole contract, 1 call", "s"), (Sa, "split, max over parts", "^")):
        ax.scatter(arr[order], yy, marker=mk, label=lab, s=28)
    ax.set_yticks(yy); ax.set_yticklabels([res[i][0] for i in order], fontsize=7)
    ax.set_xlabel("ROC AUC (0.5 = guessing, 1 = perfect)"); ax.axvline(.5, color="grey", lw=.5)
    ax.set_title(f"CUAD, {len(common)} contracts, 33 attorney flags (right is better)")
    ax.grid(alpha=.3); ax.legend(fontsize=8, loc="upper left")
    fig.tight_layout(); fig.savefig(wdir / "graph.png", dpi=130)
    (wdir / "report.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
