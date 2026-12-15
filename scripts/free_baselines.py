"""Free local baselines on real public data (DATASETS.md). No model calls, nothing spent.

Classic text classifiers (TF-IDF + logistic regression, scikit-learn) set the bar that any paid
decision-model tree must beat, and let us test flat routing against tree routing for free.

CLINC150  (data/public/clinc150, CC BY 3.0)
  flat   one classifier over 150 intents + out-of-scope
  tree   fork 1: domain (10 + out-of-scope); fork 2: intent within the chosen domain
         walk "top branch" (2 forks asked) and "top 2" (best joint probability over the 2 best domains)
  out-of-scope: table over cut-offs on the top probability (no cut-off is chosen here)
Banking77 (data/public/banking77, CC BY 4.0): flat accuracy for reference.
CUAD      (data/public/cuad, CC BY 4.0): per yes/no flag, 5-fold cross-validated ROC AUC and
          average precision (AP; the share of flagged contracts is AP's no-skill level).
Usage: python scripts/free_baselines.py [clinc|banking|cuad ...]
"""
from __future__ import annotations
import csv, json, sys
from pathlib import Path
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, average_precision_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline

DATA = Path(__file__).resolve().parents[1] / "data" / "public"


def clf(C=10.0):
    return make_pipeline(TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1),
                         LogisticRegression(C=C, max_iter=3000))


def clinc():
    d = json.loads((DATA / "clinc150" / "data_full.json").read_text())
    dom = json.loads((DATA / "clinc150" / "domains.json").read_text())
    i2d = {i: k for k, v in dom.items() for i in v}
    i2d["oos"] = "oos"
    train = d["train"] + d["oos_train"]
    test = d["test"] + d["oos_test"]
    Xtr, ytr = [t for t, _ in train], [y for _, y in train]
    Xte, yte = [t for t, _ in test], np.array([y for _, y in test])
    ins = yte != "oos"
    print(f"CLINC150: train {len(train)} (oos {len(d['oos_train'])}), test {len(test)} "
          f"(in-scope {ins.sum()}, oos {(~ins).sum()}); 10 domains x 15 intents")

    flat = clf().fit(Xtr, ytr)
    P = flat.predict_proba(Xte); cls = flat.classes_
    pf = cls[P.argmax(1)]
    print(f"\n[flat, 1 question] in-scope accuracy {np.mean(pf[ins] == yte[ins]):.1%}  "
          f"oos recall {np.mean(pf[~ins] == 'oos'):.1%}  overall {np.mean(pf == yte):.1%}")

    dtr = [i2d[y] for y in ytr]
    fork1 = clf().fit(Xtr, dtr)
    D = fork1.predict_proba(Xte); dcls = fork1.classes_
    fork2 = {}
    for k in dom:
        idx = [j for j, y in enumerate(ytr) if i2d[y] == k]
        fork2[k] = clf().fit([Xtr[j] for j in idx], [ytr[j] for j in idx])
    I = {k: m.predict_proba(Xte) for k, m in fork2.items()}
    dte = np.array([i2d[y] for y in yte])
    dtop = dcls[D.argmax(1)]
    print(f"[tree fork 1] domain accuracy (in-scope) {np.mean(dtop[ins] == dte[ins]):.1%}  "
          f"oos recall {np.mean(dtop[~ins] == 'oos'):.1%}")
    # intent accuracy at fork 2 when fork 1 was right
    right = ins & (dtop == dte)
    f2 = np.array([fork2[dte[j]].classes_[I[dte[j]][j].argmax()] for j in np.where(right)[0]])
    print(f"[tree fork 2] intent accuracy given the right domain {np.mean(f2 == yte[right]):.1%}")

    def walk(top):
        out, conf = [], []
        for j in range(len(Xte)):
            order = np.argsort(-D[j])[:top]
            best, bp = None, -1
            for o in order:
                k = dcls[o]
                if k == "oos":
                    cand, p = "oos", D[j][o]
                else:
                    q = I[k][j]; cand, p = fork2[k].classes_[q.argmax()], D[j][o] * q.max()
                if p > bp:
                    best, bp = cand, p
            out.append(best); conf.append(bp)
        return np.array(out), np.array(conf)

    for top, qs in ((1, "2 questions"), (2, "3 questions")):
        pt, _ = walk(top)
        print(f"[tree, top {top} walk, {qs}] in-scope accuracy {np.mean(pt[ins] == yte[ins]):.1%}  "
              f"oos recall {np.mean(pt[~ins] == 'oos'):.1%}  overall {np.mean(pt == yte):.1%}")

    print("\nout-of-scope by cut-off on the flat model's top probability (send to 'none' below the cut-off):")
    print("cut-off  in-scope acc  oos recall  overall")
    top = P.max(1)
    for c in (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6):
        p = np.where(top < c, "oos", pf)
        print(f"{c:>7.1f}  {np.mean(p[ins] == yte[ins]):>12.1%}  {np.mean(p[~ins] == 'oos'):>10.1%}  {np.mean(p == yte):>7.1%}")


def banking():
    rd = lambda s: list(csv.DictReader(open(DATA / "banking77" / f"{s}.csv", encoding="utf-8")))
    tr, te = rd("train"), rd("test")
    m = clf().fit([r["text"] for r in tr], [r["category"] for r in tr])
    p = m.predict([r["text"] for r in te])
    acc = np.mean(p == np.array([r["category"] for r in te]))
    print(f"\nBanking77: train {len(tr)}, test {len(te)}; flat accuracy {acc:.1%}")


def cuad():
    root = DATA / "cuad" / "CUAD_v1"
    hdr = next(csv.reader(open(root / "master_clauses.csv", encoding="utf-8", errors="replace")))
    rows = list(csv.reader(open(root / "master_clauses.csv", encoding="utf-8", errors="replace")))[1:]
    yesno = [h[:-7] for h in hdr if h.endswith("-Answer")
             if {r[hdr.index(h)].strip() for r in rows} <= {"Yes", "No"}]
    docs = json.loads((root / "CUAD_v1.json").read_text())["data"]
    texts, labels = [], {c: [] for c in yesno}
    for doc in docs:
        p = doc["paragraphs"][0]
        texts.append(p["context"])
        has = {q["id"].split("__", 1)[1]: not q["is_impossible"] for q in p["qas"]}
        for c in yesno:
            labels[c].append(has[c])
    print(f"\nCUAD: {len(texts)} contracts, {len(yesno)} yes/no flags; 5-fold cross-validation")
    print(f"{'flag':38s} {'flagged':>7s}  {'ROC AUC':>7s}  {'AP':>5s}  (AP no-skill = share flagged)")
    vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2, max_features=200000)
    X = vec.fit_transform(texts)   # unsupervised vocabulary on all texts; labels never seen here
    res = []
    for c in yesno:
        y = np.array(labels[c])
        s = np.zeros(len(y))
        for tr, te in StratifiedKFold(5, shuffle=True, random_state=0).split(X, y):
            m = LogisticRegression(C=10.0, max_iter=3000, class_weight="balanced").fit(X[tr], y[tr])
            s[te] = m.predict_proba(X[te])[:, 1]
        auc, ap = roc_auc_score(y, s), average_precision_score(y, s)
        res.append((c, y.sum(), auc, ap))
        print(f"{c:38s} {y.sum():>7d}  {auc:>7.3f}  {ap:>5.3f}  ({y.mean():.3f})")
    print(f"median ROC AUC {np.median([r[2] for r in res]):.3f}; "
          f"flags with AUC < 0.80: {sum(r[2] < 0.8 for r in res)} of {len(res)}")


if __name__ == "__main__":
    which = sys.argv[1:] or ["clinc", "banking", "cuad"]
    for w in which:
        {"clinc": clinc, "banking": banking, "cuad": cuad}[w]()
