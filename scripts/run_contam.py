"""D30 contamination checks. PAID: every call is billed.

  python scripts/run_contam.py cuad_title | clinc_reworded | banking
Each writes runs/contam/<time>_<name>/calls.jsonl. Rate-limited calls are retried with backoff.
"""
from __future__ import annotations
import csv, datetime, json, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
from pairbench.harness import load_env, decide  # noqa: E402
from run_cuad import load as cuad_load  # noqa: E402
from run_clinc_tree import flat_q, load as clinc_load, human, NONE  # noqa: E402

MODEL = "liquid/d1.3-ultra"
CAP = 2.634                 # D30: key balance
SPENT = [0.0]; LOCK = threading.Lock()


def call(key, state, qs):
    for attempt in range(5):
        if SPENT[0] >= CAP:
            return {"http": None, "seconds": 0, "answers": None, "usage": None, "provider": None, "error": "cap"}
        r = decide(key, MODEL, state, qs)
        with LOCK:
            SPENT[0] += float((r.get("usage") or {}).get("cost") or 0)
        if r["http"] not in (429, 502, 503, 504) and r["http"] is not None:
            return r
        time.sleep(2 * (attempt + 1))
    return r


def reword(t: str) -> str:
    t = t.strip().lower().rstrip("?.!").strip()
    return "quick question: " + t


def run(name, jobs, workers=4):
    key = load_env()["OPENROUTER_API_KEY"]
    out = ROOT / "runs" / "contam" / (datetime.datetime.now().strftime("%Y-%m-%dT%H%M%S") + "_" + name)
    out.mkdir(parents=True)
    f = open(out / "calls.jsonl", "w"); fl = threading.Lock()

    def one(job):
        meta, state, qs = job
        r = call(key, state, qs)
        ans = r.get("answers") or {}
        ans = {q: (a.get("probabilities") if a.get("type") == "choice" else a.get("noul")) for q, a in ans.items()
               if isinstance(a, dict)}
        with fl:
            f.write(json.dumps({**meta, "http": r["http"], "seconds": r["seconds"], "usage": r.get("usage"),
                                "provider": r.get("provider"), "answers": ans,
                                "error": r.get("error") and str(r["error"])[:300]}) + "\n"); f.flush()

    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(one, jobs))
    f.close()
    print(f"wrote {out}; {len(jobs)} jobs; measured spend so far ${SPENT[0]:.6f}")


def cuad_title():
    docs, qs, names = cuad_load()
    run("cuad_title", [({"doc": i}, {"contract_title": d["title"]}, qs) for i, d in enumerate(docs)])


def clinc_reworded():
    d, dom = clinc_load(); q = flat_q(dom)
    items = json.loads((ROOT / "runs/clinc_tree/2026-12-15T065111/sample.json").read_text())
    run("clinc_reworded", [({"i": i, "truth": y, "text": reword(t)}, {"customer_message": reword(t)}, {"q": q})
                           for i, (t, y) in enumerate(items)])


def banking():
    rows = list(csv.DictReader(open(ROOT / "data/public/banking77/test.csv", encoding="utf-8")))
    labels = sorted({r["category"] for r in rows})
    q = {"type": "choice", "instructions": "What is this bank customer asking for?",
         "criteria": {l: human(l) for l in labels}}
    run("banking", [({"i": i, "truth": r["category"]}, {"customer_message": r["text"]}, {"q": q})
                    for i, r in enumerate(rows)])


if __name__ == "__main__":
    {"cuad_title": cuad_title, "clinc_reworded": clinc_reworded, "banking": banking}[sys.argv[1]]()
