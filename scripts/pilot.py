"""Pilot: do real models find recovery cases neither trivial nor impossible?

Runs every generator solo, and every generator x decision model paired, on the first
N pairs of each tier. Grades after all model calls finish.
Usage: python3 scripts/pilot.py [pairs_per_tier]
Outputs: runs/pilot/<stamp>/results.jsonl (graded, no raw text), runs/raw/<stamp>.jsonl (raw text)
"""
import json, pathlib, sys, datetime, concurrent.futures as cf
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from pairbench.harness import load_env, run_solo, run_paired
from pairbench.pool import paid_pool
from pairbench.recovery.world import Case
from pairbench.recovery.grader import grade

ROOT = pathlib.Path(__file__).resolve().parent.parent
CASES = ROOT / "cases" / "recovery_v0"
n = int(sys.argv[1]) if len(sys.argv) > 1 else 2
env = load_env()
KEY = env["OPENROUTER_API_KEY"]
GENS = [v for k, v in sorted(env.items()) if k.startswith("GEN_MODEL")]
DSMS = [v for k, v in sorted(env.items()) if k.startswith("DSM_MODEL")]

pairs = json.loads((CASES / "pairs.json").read_text())
chosen = [p for t in (1, 2, 3) for p in [q for q in pairs if q["tier"] == t][:n]]
jobs = []
for p in chosen:
    for role in ("workable_case", "escalate_case"):
        cid = p[role]
        public = json.loads((CASES / "public" / f"{cid}.json").read_text())   # public only
        for g in GENS:
            jobs.append(("solo", g, None, p, role, cid, public))
            for d in DSMS:
                jobs.append(("paired", g, d, p, role, cid, public))

def work(job):
    mode, g, d, p, role, cid, public = job
    out = run_solo(KEY, g, public) if mode == "solo" else run_paired(KEY, g, d, public)
    return job, out

stamp = datetime.datetime.now().strftime("%Y-%m-%dT%H%M%S")
outdir = ROOT / "runs" / "pilot" / stamp; outdir.mkdir(parents=True, exist_ok=True)
rawdir = ROOT / "runs" / "raw"; rawdir.mkdir(parents=True, exist_ok=True)
print(f"{len(jobs)} runs ({len(chosen)} pairs x 2 cases x {len(GENS)} gens x (1 solo + {len(DSMS)} paired))", flush=True)

results = []
with paid_pool(12) as ex, open(rawdir / f"pilot_{stamp}.jsonl", "w") as raw:
    for i, fut in enumerate(cf.as_completed([ex.submit(work, j) for j in jobs]), 1):
        (mode, g, d, p, role, cid, _), out = fut.result()
        raw.write(json.dumps({"case_id": cid, "mode": mode, "gen": g, "dsm": d, **out}) + "\n")
        # grading happens here, after the model calls for this run are complete
        case = Case.from_dict(json.loads((CASES / "truth" / f"{cid}.json").read_text())["case"])
        gr = grade(case, out["submission"])
        tok_in = sum((c.get("usage") or {}).get("prompt_tokens", 0) or (c.get("usage") or {}).get("input_tokens", 0) for c in out["calls"])
        tok_out = sum((c.get("usage") or {}).get("completion_tokens", 0) or (c.get("usage") or {}).get("output_tokens", 0) for c in out["calls"])
        cost = sum((c.get("usage") or {}).get("cost", 0) or 0 for c in out["calls"])
        results.append({"pair_id": p["pair_id"], "tier": p["tier"], "twin": role, "case_id": cid,
                        "mode": mode, "gen": g, "dsm": d, "outcome": gr["outcome"], "correct": gr["correct"],
                        "failure_stage": out.get("failure_stage"), "failure": str(out.get("failure"))[:300] if out.get("failure") else None,
                        "http": [c["http"] for c in out["calls"]],
                        "finish": [c.get("finish_reason") for c in out["calls"]],
                        "seconds": round(sum(c["seconds"] for c in out["calls"]), 2),
                        "tokens_in": tok_in, "tokens_out": tok_out, "cost": round(cost, 6)})
        if i % 20 == 0:
            print(f"  {i}/{len(jobs)} done", flush=True)

(outdir / "results.jsonl").write_text("\n".join(json.dumps(r) for r in results) + "\n")
print("saved", outdir / "results.jsonl")
