"""Free checks after D30 (owner approved 2026-12-15). No API calls.

  strong    stronger free baseline: sentence embeddings (sentence-transformers/all-mpnet-base-v2,
            Apache-2.0 per its model card) + logistic regression, on CLINC150, Banking77 and CUAD,
            compared with the decision model on the same items
  operating CUAD at practical settings: missed clauses and false alarms for the decision model (D29 arm W)
            and the free TF-IDF classifier, at the model's natural cut-off 0.5 and at the cut-off
            that catches 95% of flagged contracts
Writes runs/free_checks_2/<name>.txt
"""
from __future__ import annotations
import csv, json, sys
from pathlib import Path
import numpy as np
from scipy.stats import binomtest
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
OUT = ROOT / "runs" / "free_checks_2"; OUT.mkdir(parents=True, exist_ok=True)
NONE = "none_of_these"
EMB = "sentence-transformers/all-mpnet-base-v2"


def jl(p):
    return [json.loads(l) for l in open(p)]


def mcnemar(a, b):
    x, y = int((a & ~b).sum()), int((~a & b).sum())
    return x, y, (binomtest(x, x + y).pvalue if x + y else 1.0)


def strong():
    from sentence_transformers import SentenceTransformer
    m = SentenceTransformer(EMB, device="mps")
    enc = lambda t: m.encode(t, batch_size=64, normalize_embeddings=True, show_progress_bar=False)
    L = [f"embedding model {EMB}; classifier: logistic regression on the embeddings"]

    # CLINC150
    d = json.loads((ROOT / "data/public/clinc150/data_full.json").read_text())
    tr = d["train"] + d["oos_train"]
    clf = LogisticRegression(C=10.0, max_iter=5000).fit(enc([t for t, _ in tr]), [y for _, y in tr])
    te = d["test"] + d["oos_test"]
    P = clf.predict_proba(enc([t for t, _ in te])); cls = clf.classes_; yt = np.array([y for _, y in te])
    p = cls[P.argmax(1)]; ins = yt != "oos"
    L.append(f"\nCLINC150 full test: in-scope {np.mean(p[ins] == yt[ins]):.1%}, out-of-scope caught {np.mean(p[~ins] == 'oos'):.1%}")
    items = json.loads((ROOT / "runs/clinc_tree/2026-12-15T065111/sample.json").read_text())
    Ps = clf.predict_proba(enc([t for t, _ in items])); ps = cls[Ps.argmax(1)]; top = Ps.max(1)
    ys = np.array([y for _, y in items]); ins_s = ys != "oos"
    flat = {r["i"]: r for r in jl(ROOT / "runs/clinc_flat/2026-12-15T081835/calls.jsonl")}
    def pick(r):
        pr = r["answer"]["probabilities"]; b = max(pr, key=pr.get); return "oos" if b == NONE else b
    dm = np.array([pick(flat[i]) for i in range(len(items))])
    L.append(f"same 550 as D28: embeddings in-scope {np.mean(ps[ins_s] == ys[ins_s]):.1%}, caught {np.mean(ps[~ins_s] == 'oos'):.1%}; "
             f"decision model in-scope {np.mean(dm[ins_s] == ys[ins_s]):.1%}, caught {np.mean(dm[~ins_s] == 'oos'):.1%}")
    a, b, pv = mcnemar(dm == ys, ps == ys)
    L.append(f"  all 550 right: model {(dm == ys).sum()}, embeddings {(ps == ys).sum()}; model-only {a}, embeddings-only {b}; McNemar p={pv:.4f}")
    L.append("  embeddings cut-off curve (send to none below cut-off): cut in-scope/caught")
    for c in (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7):
        q = np.where(top < c, "oos", ps)
        L.append(f"    {c:.1f}  {np.mean(q[ins_s] == ys[ins_s]):.1%} / {np.mean(q[~ins_s] == 'oos'):.1%}")

    # Banking77
    rd = lambda s: list(csv.DictReader(open(ROOT / f"data/public/banking77/{s}.csv", encoding="utf-8")))
    btr, bte = rd("train"), rd("test")
    bc = LogisticRegression(C=10.0, max_iter=5000).fit(enc([r["text"] for r in btr]), [r["category"] for r in btr])
    bp = bc.predict(enc([r["text"] for r in bte]))
    import glob
    R = {r["i"]: r for r in jl(glob.glob(str(ROOT / "runs/contam/*_banking/calls.jsonl"))[0])}
    ok = [i for i in R if R[i]["http"] == 200 and R[i]["answers"].get("q")]
    dmr = np.array([max(R[i]["answers"]["q"], key=R[i]["answers"]["q"].get) == bte[i]["category"] for i in ok])
    emr = np.array([bp[i] == bte[i]["category"] for i in ok])
    a, b, pv = mcnemar(dmr, emr)
    L.append(f"\nBanking77 ({len(ok)} answered by the model): embeddings {emr.mean():.1%}, decision model {dmr.mean():.1%}; "
             f"model-only {a}, embeddings-only {b}; McNemar p={pv:.4f}")

    # CUAD: pieces of ~1,500 characters, contract vector = mean and max of piece embeddings
    from run_cuad import load
    docs, qs, names = load()
    vecs = []
    for dd in docs:
        t = dd["text"]; pieces = [t[i:i + 1500] for i in range(0, len(t), 1500)] or [""]
        E = enc(pieces); vecs.append(np.concatenate([E.mean(0), E.max(0)]))
    X = np.array(vecs)
    W = {r["doc"]: r for r in jl(ROOT / "runs/cuad/2026-12-15T093253_W/calls.jsonl")
         if r["http"] == 200 and len(r["answers"]) == len(names) and all(isinstance(v, (int, float)) for v in r["answers"].values())}
    common = np.array(sorted(W))
    L.append(f"\nCUAD ({len(common)} contracts the model read whole), 5-fold; AUC embeddings vs decision model (D29 W)")
    ea, ma = [], []
    for k, c in enumerate(names):
        y = np.array([dd["labels"][c] for dd in docs]); s = np.zeros(len(y))
        for tri, tei in StratifiedKFold(5, shuffle=True, random_state=0).split(X, y):
            s[tei] = LogisticRegression(C=1.0, max_iter=5000, class_weight="balanced").fit(X[tri], y[tri]).predict_proba(X[tei])[:, 1]
        e = roc_auc_score(y[common], s[common]); mm = roc_auc_score(y[common], [W[i]["answers"][f"f{k}"] for i in common])
        ea.append(e); ma.append(mm)
        L.append(f"  {c:36s} embeddings {e:.3f}  model {mm:.3f}")
    ea, ma = np.array(ea), np.array(ma); k = int((ma > ea).sum())
    L.append(f"median AUC: embeddings {np.median(ea):.3f}, decision model {np.median(ma):.3f}; "
             f"model higher on {k} of {len(ma)} flags (sign test p={binomtest(k, len(ma)).pvalue:.4f})")
    (OUT / "strong.txt").write_text("\n".join(L) + "\n"); print("\n".join(L))


def operating():
    from run_cuad import load
    from sklearn.feature_extraction.text import TfidfVectorizer
    docs, qs, names = load()
    W = {r["doc"]: r for r in jl(ROOT / "runs/cuad/2026-12-15T093253_W/calls.jsonl")
         if r["http"] == 200 and len(r["answers"]) == len(names) and all(isinstance(v, (int, float)) for v in r["answers"].values())}
    common = np.array(sorted(W))
    X = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2, max_features=200000).fit_transform([d["text"] for d in docs])
    L = [f"CUAD, {len(common)} contracts, 33 flags. 'missed' = flagged by attorneys but not by the method; "
         f"'false alarms' = raised by the method on contracts attorneys did not flag.",
         f"{'flag':36s} {'flagged':>7s} | model@0.5 missed/false | model@95%catch false | free@95%catch false"]
    tot = {"flagged": 0, "m_miss": 0, "m_fa": 0, "m95_fa": 0, "f95_fa": 0, "neg": 0}

    def at95(y, s):
        pos = np.sort(s[y])[::-1]; thr = pos[int(np.ceil(0.95 * len(pos))) - 1]
        return int(((s >= thr) & ~y).sum())
    for k, c in enumerate(names):
        yall = np.array([d["labels"][c] for d in docs]); sf = np.zeros(len(yall))
        for tri, tei in StratifiedKFold(5, shuffle=True, random_state=0).split(X, yall):
            sf[tei] = LogisticRegression(C=10.0, max_iter=3000, class_weight="balanced").fit(X[tri], yall[tri]).predict_proba(X[tei])[:, 1]
        y = yall[common]; sm = np.array([W[i]["answers"][f"f{k}"] for i in common]); sfc = sf[common]
        miss = int((y & (sm < 0.5)).sum()); fa = int((~y & (sm >= 0.5)).sum())
        m95, f95 = at95(y, sm), at95(y, sfc)
        for key, v in (("flagged", int(y.sum())), ("m_miss", miss), ("m_fa", fa), ("m95_fa", m95), ("f95_fa", f95), ("neg", int((~y).sum()))):
            tot[key] += v
        L.append(f"{c:36s} {int(y.sum()):>7d} | {miss:>5d} / {fa:<5d}          | {m95:>5d}               | {f95:>5d}")
    L.append(f"\nTOTAL over 33 flags: {tot['flagged']} flagged (contract, flag) pairs, {tot['neg']} not flagged")
    L.append(f"  decision model at 0.5: missed {tot['m_miss']} ({tot['m_miss'] / tot['flagged']:.1%}), "
             f"false alarms {tot['m_fa']} ({tot['m_fa'] / tot['neg']:.1%} of unflagged)")
    L.append(f"  catching 95% of each flag: false alarms decision model {tot['m95_fa']} "
             f"({tot['m95_fa'] / tot['neg']:.1%}); free TF-IDF {tot['f95_fa']} ({tot['f95_fa'] / tot['neg']:.1%})")
    (OUT / "operating.txt").write_text("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    {"strong": strong, "operating": operating}[sys.argv[1]]()
