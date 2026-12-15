"""D27 analysis: score the decision-model tree run against the free classifier on the same 550 queries.

Usage: python scripts/analyze_clinc_tree.py runs/clinc_tree/<time>
Writes report.txt and graph.png into that folder.
"""
from __future__ import annotations
import json, sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from free_baselines import clf  # noqa: E402

NONE = "none_of_these"
CUTS = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8]


def main(run: Path, flat_run: Path | None = None):
    items = json.loads((run / "sample.json").read_text())
    calls = [json.loads(l) for l in open(run / "calls.jsonl")]
    by = {}
    for c in calls:
        by.setdefault(c["i"], []).append(c)
    bad = [c for c in calls if c["http"] != 200 or not (c["answer"] or {}).get("probabilities")]
    truth = np.array([y for _, y in items]); ins = truth != "oos"

    preds = {"top branch (2 calls)": [], "top 2 (3 calls)": []}
    conf = {k: [] for k in preds}
    secs_tb, secs_t2, cost_tb, cost_t2 = [], [], [], []
    for i in range(len(items)):
        cs = by.get(i, [])
        f1 = next((c for c in cs if c["fork"] == 1), None)
        p1 = (f1 or {}).get("answer", {}).get("probabilities") or {}
        f2 = [c for c in cs if c["fork"] == 2]
        order = [k for k in sorted(p1, key=p1.get, reverse=True)]
        cands = []
        for c in f2:
            p2 = c["answer"].get("probabilities") or {}
            if p2:
                best = max(p2, key=p2.get)
                cands.append((c["domain"], best, p1.get(c["domain"], 0) * p2[best]))
        # top branch: follow fork 1's top pick only
        if not order or order[0] == NONE:
            tb, tbc = "oos", 0.0
        else:
            m = [x for x in cands if x[0] == order[0]]
            tb, tbc = (m[0][1], m[0][2]) if m else ("oos", 0.0)
        # top 2: best joint probability among the asked domains and "none of these"
        opts = [(x[1], x[2]) for x in cands] + [("oos", p1.get(NONE, 0))]
        t2, t2c = max(opts, key=lambda x: x[1]) if p1 else ("oos", 0.0)
        preds["top branch (2 calls)"].append(tb); conf["top branch (2 calls)"].append(tbc)
        preds["top 2 (3 calls)"].append(t2); conf["top 2 (3 calls)"].append(t2c if t2 != "oos" else 1 - t2c)
        top_dom = [c for c in f2 if order and c["domain"] == next((k for k in order if k != NONE), None)]
        s1 = (f1 or {}).get("seconds", 0)
        secs_tb.append(s1 + sum(c["seconds"] for c in top_dom))
        secs_t2.append(s1 + max([c["seconds"] for c in f2] or [0]))   # fork-2 calls can run side by side
        cst = lambda cc: float((cc.get("usage") or {}).get("cost") or 0)
        cost_tb.append((cst(f1) if f1 else 0) + sum(cst(c) for c in top_dom))
        cost_t2.append(sum(cst(c) for c in cs))

    # free classifier, trained as in free_baselines.py, scored on the same 550
    d = json.loads((ROOT / "data/public/clinc150/data_full.json").read_text())
    train = d["train"] + d["oos_train"]
    m = clf().fit([t for t, _ in train], [y for _, y in train])
    P = m.predict_proba([t for t, _ in items]); fp = m.classes_[P.argmax(1)]; ftop = P.max(1)

    def point(p):
        p = np.array(p)
        return np.mean(p[ins] == truth[ins]), np.mean(p[~ins] == "oos")

    lines = [f"run {run.name}: {len(items)} queries ({ins.sum()} in-scope, {(~ins).sum()} out-of-scope); "
             f"{len(calls)} calls, {len(bad)} failed or empty",
             f"measured cost: total ${sum(cost_t2):.6f}; per query top branch ${np.mean(cost_tb):.7f}, "
             f"top 2 ${np.mean(cost_t2):.7f}",
             f"seconds per query (calls in sequence; fork-2 calls side by side for top 2): "
             f"top branch median {np.median(secs_tb):.2f}, top 2 median {np.median(secs_t2):.2f}",
             f"providers: {sorted({c.get('provider') for c in calls})}", "",
             "method                      in-scope acc  out-of-scope caught"]
    fa, fo = point(fp)
    lines.append(f"{'free classifier (cut 0)':28s}{fa:>12.1%}  {fo:>18.1%}")
    for k, p in preds.items():
        a, o = point(p)
        lines.append(f"{'decision tree, ' + k:28s}{a:>12.1%}  {o:>18.1%}")
    f1_dom = []
    for i, (_, y) in enumerate(items):
        f1 = next((c for c in by.get(i, []) if c["fork"] == 1), None)
        p1 = (f1 or {}).get("answer", {}).get("probabilities") or {}
        f1_dom.append(max(p1, key=p1.get) if p1 else None)
    dom = json.loads((ROOT / "data/public/clinc150/domains.json").read_text())
    i2d = {i: k for k, v in dom.items() for i in v}; i2d["oos"] = NONE
    td = np.array([i2d[y] for y in truth]); f1_dom = np.array(f1_dom)
    lines.append(f"\nfork 1 (domain) right, in-scope: {np.mean(f1_dom[ins] == td[ins]):.1%}; "
                 f"'none of these' chosen for out-of-scope: {np.mean(f1_dom[~ins] == NONE):.1%}")

    lines.append("\ncut-off curves (send to 'none' when the top probability is below the cut-off)")
    lines.append("cut   free: in-scope / caught    tree top 2: in-scope / caught")
    fig, ax = plt.subplots(figsize=(6, 4.5))
    curves = {}
    for name, (pp, cc) in {"free classifier": (fp, ftop),
                           "decision tree, top 2": (np.array(preds["top 2 (3 calls)"]),
                                                    np.array([max(x) for x in zip(conf["top 2 (3 calls)"])]))}.items():
        pts = []
        for c in CUTS:
            q = np.where((cc < c) & (pp != "oos"), "oos", pp)
            pts.append(point(q))
        curves[name] = pts
        ax.plot([o for _, o in pts], [a for a, _ in pts], marker="o", label=name)
    for c, a, b in zip(CUTS, curves["free classifier"], curves["decision tree, top 2"]):
        lines.append(f"{c:.1f}   {a[0]:>6.1%} / {a[1]:>6.1%}          {b[0]:>6.1%} / {b[1]:>6.1%}")
    if flat_run:
        fc = {json.loads(l)["i"]: json.loads(l) for l in open(flat_run / "calls.jsonl")}
        assert json.loads((flat_run / "sample.json").read_text()) == items, "flat run used a different sample"
        fbad = sum(1 for c in fc.values() if not (c["answer"] or {}).get("probabilities"))
        fl, fconf, fsec, fcost = [], [], [], []
        for i in range(len(items)):
            pr = (fc.get(i) or {}).get("answer", {}).get("probabilities") or {}
            b = max(pr, key=pr.get) if pr else NONE
            fl.append("oos" if b == NONE else b); fconf.append(pr.get(b, 0))
            fsec.append((fc.get(i) or {}).get("seconds", 0))
            fcost.append(float(((fc.get(i) or {}).get("usage") or {}).get("cost") or 0))
        fl, fconf = np.array(fl), np.array(fconf)
        a, o = point(fl)
        lines.append(f"\nflat decision call (1 call, 151 options): {len(fc)} calls, {fbad} failed or empty; "
                     f"in-scope {a:.1%}, out-of-scope caught {o:.1%}; cost per query ${np.mean(fcost):.7f}; "
                     f"median seconds {np.median(fsec):.2f}")
        pts = []
        for c in CUTS:
            q = np.where((fconf < c) & (fl != "oos"), "oos", fl)
            pts.append(point(q))
        lines.append("cut   flat call: in-scope / caught")
        for c, x in zip(CUTS, pts):
            lines.append(f"{c:.1f}   {x[0]:>6.1%} / {x[1]:>6.1%}")
        ax.plot([o for _, o in pts], [a for a, _ in pts], marker="s", label="one flat decision call (151 options)")
    for k, p in preds.items():
        a, o = point(p)
        ax.scatter([o], [a], marker="*", s=160, label=f"tree, {k}, no cut-off", zorder=5)
    ax.set_xlabel("out-of-scope requests caught"); ax.set_ylabel("in-scope accuracy")
    ax.set_title(f"CLINC150, same {len(items)} queries (up and right is better)")
    ax.grid(alpha=.3); ax.legend(fontsize=8, loc="lower left")
    fig.tight_layout(); fig.savefig(run / "graph.png", dpi=130)
    (run / "report.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else None)
