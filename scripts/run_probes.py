"""Run a case set solo on the probe models (GEN_MODEL_* + PROBE_MODEL_* in .env).

Only public case files are sent. Grading uses truth files after each run completes.
Usage: python3 scripts/run_probes.py [case_set] [max_pairs_per_group] [--resume <earlier results.jsonl>] [--max-cost X]
  case_set defaults to probes_v1; groups are components (probes) or settings (stress).
  --resume keeps the earlier run's completed calls (HTTP 200) and runs only the rest.
  --max-cost stops the run once the cost OpenRouter reports for this run reaches X (calls already
  in flight finish, so the total can go slightly over). Resume later to finish.
A call refused by the API (any non-200) is recorded as not run, never graded as a wrong answer.
The run stops at the first "key limit exceeded" refusal.
Outputs: runs/<case_set>/<stamp>/results.jsonl ; raw model text in runs/raw/<case_set>_<stamp>.jsonl
"""
import json, pathlib, sys, datetime, concurrent.futures as cf
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from pairbench.harness import load_env, run_solo
from pairbench.pool import paid_pool
from pairbench.recovery.world import Case
from pairbench.recovery.grader import grade

ROOT = pathlib.Path(__file__).resolve().parent.parent
args = sys.argv[1:]
resume, max_cost = None, None
if "--max-cost" in args:
    i = args.index("--max-cost"); max_cost = float(args[i + 1]); del args[i:i + 2]
if "--resume" in args:
    i = args.index("--resume"); resume = pathlib.Path(args[i + 1]); del args[i:i + 2]
SET = args[0] if args else "probes_v1"
CASES = ROOT / "cases" / SET
limit = int(args[1]) if len(args) > 1 else 10_000
env = load_env()
KEY = env["OPENROUTER_API_KEY"]
MODELS = [v for k, v in sorted(env.items()) if k.startswith(("GEN_MODEL", "PROBE_MODEL"))]

pairs = json.loads((CASES / "pairs.json").read_text())
by_comp = {}
for p in pairs:
    by_comp.setdefault(p.get("setting") or p["component"], []).append(p)
chosen = [p for ps in by_comp.values() for p in ps[:limit]]
jobs = [(m, p, role) for p in chosen for role in ("workable_case", "escalate_case") for m in MODELS]
kept = []
if resume:
    kept = [r for r in map(json.loads, resume.read_text().splitlines()) if r["http"] == 200]
    done = {(r["case_id"], r["model"]) for r in kept}
    jobs = [j for j in jobs if (j[1][j[2]], j[0]) not in done]
    print(f"resuming: {len(kept)} completed calls kept from {resume}", flush=True)

stamp = datetime.datetime.now().strftime("%Y-%m-%dT%H%M%S")
outdir = ROOT / "runs" / ("probes" if SET == "probes_v1" else SET) / stamp; outdir.mkdir(parents=True, exist_ok=True)
rawdir = ROOT / "runs" / "raw"; rawdir.mkdir(parents=True, exist_ok=True)
print(f"{len(jobs)} runs: {len(chosen)} pairs x 2 x {len(MODELS)} models {MODELS}", flush=True)


def work(job):
    m, p, role = job
    public = json.loads((CASES / "public" / f"{p[role]}.json").read_text())
    return job, run_solo(KEY, m, public)


results, refused, stopped, spent = list(kept), 0, False, 0.0
with paid_pool(16) as ex, open(rawdir / f"{SET}_{stamp}.jsonl", "w") as raw:
    futs = [ex.submit(work, j) for j in jobs]
    for i, fut in enumerate(cf.as_completed(futs), 1):
        if fut.cancelled():
            continue
        (m, p, role), out = fut.result()
        cid = p[role]
        raw.write(json.dumps({"case_id": cid, "model": m, **out}) + "\n")
        c = out["calls"][0]; u = c.get("usage") or {}
        spent += u.get("cost", 0) or 0
        if max_cost is not None and spent >= max_cost and not stopped:
            stopped = True
            print(f"STOPPING: reported cost {spent:.3f} reached --max-cost {max_cost}", flush=True)
            for f in futs:
                f.cancel()
        if c["http"] != 200:                      # not run: never graded as a wrong answer
            refused += 1
            if "Key limit exceeded" in json.dumps(c.get("error")) and not stopped:
                stopped = True
                print("STOPPING: API key spending limit reached; remaining calls cancelled", flush=True)
                for f in futs:
                    f.cancel()
            continue
        case = Case.from_dict(json.loads((CASES / "truth" / f"{cid}.json").read_text())["case"])
        g = grade(case, out["submission"])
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
missing = len(jobs) - (len(results) - len(kept))
print(f"saved {outdir / 'results.jsonl'}: {len(results)} graded calls; {missing} not run ({refused} refused by the API); "
      f"reported cost this run {spent:.3f}")
