"""Stage 1 role quizzes (ROLES_DESIGN.md): every decision model (DSM_MODEL_* in .env) answers
every quiz item built from the chosen stress settings. No generator is involved.

Usage: python3 scripts/run_roles.py <setting>[,<setting>...] [pairs_per_setting]
Outputs: runs/roles/<stamp>/items.jsonl (one row per item x model, scored)
         runs/raw/roles_<stamp>.jsonl (raw API responses)
A refused or failed call is recorded as not run; its items are not scored.
"""
import json, pathlib, random, sys, datetime, concurrent.futures as cf
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from pairbench.harness import load_env, decide, MAX_QUESTIONS
from pairbench.pool import paid_pool
from pairbench.recovery.world import Case
from pairbench.roles import quiz_items, score

ROOT = pathlib.Path(__file__).resolve().parent.parent
CASES = ROOT / "cases" / "stress_v1"
settings = sys.argv[1].split(",")
n = int(sys.argv[2]) if len(sys.argv) > 2 else 10
env = load_env()
KEY = env["OPENROUTER_API_KEY"]
MODELS = [v for k, v in sorted(env.items()) if k.startswith("DSM_MODEL")]

pairs = [p for p in json.loads((CASES / "pairs.json").read_text()) if p["setting"] in settings]
pairs = [p for s in settings for p in [q for q in pairs if q["setting"] == s][:n]]
batches = []                               # (case_id, setting, items) with at most MAX_QUESTIONS items each
for p in pairs:
    for role in ("workable_case", "escalate_case"):
        cid = p[role]
        truth = json.loads((CASES / "truth" / f"{cid}.json").read_text())
        public = json.loads((CASES / "public" / f"{cid}.json").read_text())
        items = quiz_items(Case.from_dict(truth["case"]), truth["plan"], random.Random(cid))
        for i in range(0, len(items), MAX_QUESTIONS):
            batches.append((cid, p, role, public["records"], items[i:i + MAX_QUESTIONS]))
jobs = [(m, b) for b in batches for m in MODELS]
stamp = datetime.datetime.now().strftime("%Y-%m-%dT%H%M%S")
outdir = ROOT / "runs" / "roles" / stamp; outdir.mkdir(parents=True, exist_ok=True)
rawdir = ROOT / "runs" / "raw"; rawdir.mkdir(parents=True, exist_ok=True)
print(f"{len(jobs)} calls: {len(batches)} question batches x {len(MODELS)} models {MODELS}; "
      f"{sum(len(b[4]) for b in batches)} items per model", flush=True)


def work(job):
    m, (cid, p, role, records, items) = job
    qs = {f"q{i}": it["question"] for i, it in enumerate(items)}
    return job, decide(KEY, m, records, qs)


rows, refused, stopped = [], 0, False
with paid_pool(12) as ex, open(rawdir / f"roles_{stamp}.jsonl", "w") as raw:
    futs = [ex.submit(work, j) for j in jobs]
    for k, fut in enumerate(cf.as_completed(futs), 1):
        if fut.cancelled():
            continue
        (m, (cid, p, role, records, items)), d = fut.result()
        raw.write(json.dumps({"case_id": cid, "model": m, **d}) + "\n")
        if d["http"] != 200:
            refused += 1
            if "Key limit exceeded" in json.dumps(d.get("error")) and not stopped:
                stopped = True
                print("STOPPING: API key spending limit reached", flush=True)
                for f in futs:
                    f.cancel()
            continue
        cost = (d.get("usage") or {}).get("cost", 0) or 0
        for i, it in enumerate(items):
            s = score(it, (d["answers"] or {}).get(f"q{i}"))
            rows.append({"model": m, "case_id": cid, "setting": p["setting"], "pair_id": p["pair_id"], "twin": role,
                         "role": it["role"], "venue": it["venue"], "check": it.get("check"), "field": it.get("field"),
                         "component": it.get("component"), "truth": it["truth"], **s,
                         "call_cost": cost, "call_items": len(items), "seconds": d["seconds"]})
        if k % 100 == 0:
            print(f"  {k}/{len(jobs)}", flush=True)
(outdir / "items.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
print(f"saved {outdir / 'items.jsonl'}: {len(rows)} scored items; {refused} calls refused or failed")
