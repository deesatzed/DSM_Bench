"""Run a case set solo on the probe models (GEN_MODEL_* + PROBE_MODEL_* in .env).

Only public case files are sent. Grading uses truth files after each run completes.
Usage: python3 scripts/run_probes.py [case_set] [max_pairs_per_group]
  case_set defaults to probes_v1; groups are components (probes) or settings (stress).
Outputs: runs/<case_set>/<stamp>/results.jsonl ; raw model text in runs/raw/<case_set>_<stamp>.jsonl
"""
import json, pathlib, sys, datetime, concurrent.futures as cf
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from pairbench.harness import load_env, run_solo
from pairbench.recovery.world import Case
from pairbench.recovery.grader import grade

ROOT = pathlib.Path(__file__).resolve().parent.parent
SET = sys.argv[1] if len(sys.argv) > 1 else "probes_v1"
CASES = ROOT / "cases" / SET
limit = int(sys.argv[2]) if len(sys.argv) > 2 else 10_000
env = load_env()
KEY = env["OPENROUTER_API_KEY"]
MODELS = [v for k, v in sorted(env.items()) if k.startswith(("GEN_MODEL", "PROBE_MODEL"))]

pairs = json.loads((CASES / "pairs.json").read_text())
by_comp = {}
for p in pairs:
    by_comp.setdefault(p.get("setting") or p["component"], []).append(p)
chosen = [p for ps in by_comp.values() for p in ps[:limit]]
jobs = [(m, p, role) for p in chosen for role in ("workable_case", "escalate_case") for m in MODELS]

stamp = datetime.datetime.now().strftime("%Y-%m-%dT%H%M%S")
outdir = ROOT / "runs" / ("probes" if SET == "probes_v1" else SET) / stamp; outdir.mkdir(parents=True, exist_ok=True)
rawdir = ROOT / "runs" / "raw"; rawdir.mkdir(parents=True, exist_ok=True)
print(f"{len(jobs)} runs: {len(chosen)} pairs x 2 x {len(MODELS)} models {MODELS}", flush=True)


def work(job):
    m, p, role = job
    public = json.loads((CASES / "public" / f"{p[role]}.json").read_text())
    return job, run_solo(KEY, m, public)


results = []
with cf.ThreadPoolExecutor(max_workers=16) as ex, open(rawdir / f"{SET}_{stamp}.jsonl", "w") as raw:
    for i, fut in enumerate(cf.as_completed([ex.submit(work, j) for j in jobs]), 1):
        (m, p, role), out = fut.result()
        cid = p[role]
        raw.write(json.dumps({"case_id": cid, "model": m, **out}) + "\n")
        case = Case.from_dict(json.loads((CASES / "truth" / f"{cid}.json").read_text())["case"])
        g = grade(case, out["submission"])
        c = out["calls"][0]; u = c.get("usage") or {}
        results.append({"pair_id": p["pair_id"], "setting": p.get("setting"), "stacked": p.get("stacked"),
                        "component": p["component"], "world": p["world"],
                        "field": p["decisive_fact"]["field"], "twin": role, "case_id": cid, "model": m,
                        "outcome": g["outcome"], "correct": g["correct"], "http": c["http"],
                        "finish": c.get("finish_reason"), "seconds": c["seconds"],
                        "tokens_in": u.get("prompt_tokens", 0), "tokens_out": u.get("completion_tokens", 0),
                        "cost": u.get("cost", 0) or 0})
        if i % 100 == 0:
            print(f"  {i}/{len(jobs)}", flush=True)

(outdir / "results.jsonl").write_text("\n".join(json.dumps(r) for r in results) + "\n")
print("saved", outdir / "results.jsonl")
