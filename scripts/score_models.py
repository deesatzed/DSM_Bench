"""Rough per-model score: models that passed the screen answer several more matched pairs, solo.

Takes the passing models from a screen.jsonl (scripts/screen_models.py), skips "~" latest-pointer
aliases (they duplicate a listed model), and runs each on every given pair (2 calls per pair).
Models run cheapest first and each model's calls are queued together, so if --max-cost or the key
limit stops the run, the models left out are the most expensive ones, not half-finished ones.
Refused calls (non-200) are recorded but never graded.

Usage: python3 scripts/score_models.py <screen.jsonl> <case_set> <pair_id,pair_id,...> [--max-cost X] [--resume raw.jsonl]
                                      [--only models.txt] [--tag name]
  --only: run just the model ids listed in this file (one per line), e.g. a panel chosen by rule D15.
  --tag: label added to the output folder name (e.g. pilotA).
  --resume: re-grade the HTTP-200 calls in an earlier raw file and run only the rest (refused calls are retried).
  --max-cost counts only calls made in this run.
Output: runs/score/<stamp>/score.jsonl (one row per model) and runs/raw/score_<stamp>.jsonl.
"""
import json, pathlib, sys, datetime, concurrent.futures as cf
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from pairbench.harness import load_env, run_solo
from pairbench.pool import paid_pool
from pairbench.recovery.world import Case
from pairbench.recovery.grader import grade

ROOT = pathlib.Path(__file__).resolve().parent.parent
args = sys.argv[1:]
max_cost = None
if "--max-cost" in args:
    i = args.index("--max-cost"); max_cost = float(args[i + 1]); del args[i:i + 2]
resume = only = tag = None
if "--only" in args:
    i = args.index("--only"); only = set(pathlib.Path(args[i + 1]).read_text().split()); del args[i:i + 2]
if "--tag" in args:
    i = args.index("--tag"); tag = args[i + 1]; del args[i:i + 2]
if "--resume" in args:
    i = args.index("--resume"); resume = args[i + 1]; del args[i:i + 2]
screen_file, case_set, pair_ids = args[0], args[1], args[2].split(",")
KEY = load_env()["OPENROUTER_API_KEY"]
ROLES = ("workable_case", "escalate_case")

screen = [json.loads(l) for l in pathlib.Path(screen_file).read_text().splitlines() if l.strip()]
models = sorted((r["price_out"], r["price_in"], r["model"]) for r in screen
                if r.get("pass") and not r["model"].startswith("~") and (only is None or r["model"] in only))
if only and len(models) != len(only):
    sys.exit(f"--only lists {len(only)} models but {len(models)} of them passed the screen: "
             f"{sorted(only - {m for _, _, m in models})}")
CASES = ROOT / "cases" / case_set
pairs = {p["pair_id"]: p for p in json.loads((CASES / "pairs.json").read_text())}
public, truth = {}, {}
for pid in pair_ids:
    for r in ROLES:
        cid = pairs[pid][r]
        public[(pid, r)] = json.loads((CASES / "public" / f"{cid}.json").read_text())
        truth[(pid, r)] = Case.from_dict(json.loads((CASES / "truth" / f"{cid}.json").read_text())["case"])
stamp = datetime.datetime.now().strftime("%Y-%m-%dT%H%M%S") + (f"_{tag}" if tag else "")
outdir = ROOT / "runs" / "score" / stamp; outdir.mkdir(parents=True, exist_ok=True)
rawdir = ROOT / "runs" / "raw"; rawdir.mkdir(parents=True, exist_ok=True)
print(f"{len(models)} models x {len(pair_ids)} pairs x 2 calls on {case_set}; max cost {max_cost}", flush=True)


def work(job):
    model, pid, role = job
    return job, run_solo(KEY, model, public[(pid, role)])


calls, spent, stopped = {}, 0.0, False


def record(model, pid, role, out):
    c = out["calls"][0]; u = c.get("usage") or {}
    g = grade(truth[(pid, role)], out["submission"]) if c["http"] == 200 else None
    calls[(model, pid, role)] = {"http": c["http"], "finish": c.get("finish_reason"),
                                 "cost": u.get("cost", 0) or 0, "tokens_out": u.get("completion_tokens", 0),
                                 "outcome": g["outcome"] if g else None, "correct": bool(g and g["correct"])}
    return c, u


carried = []
if resume:
    for line in pathlib.Path(resume).read_text().splitlines():
        r = json.loads(line)
        if r["calls"][0]["http"] == 200 and (r["pair_id"], r["role"]) in truth:
            carried.append(r); record(r["model"], r["pair_id"], r["role"], r)
    print(f"resumed {len(carried)} graded calls from {resume}", flush=True)
jobs = [(m, pid, r) for _, _, m in models for pid in pair_ids for r in ROLES if (m, pid, r) not in calls]
with paid_pool(16) as ex, open(rawdir / f"score_{stamp}.jsonl", "w", buffering=1) as raw:
    for r in carried:
        raw.write(json.dumps(r) + "\n")
    futs = [ex.submit(work, j) for j in jobs]
    for fut in cf.as_completed(futs):
        if fut.cancelled():
            continue
        (model, pid, role), out = fut.result()
        raw.write(json.dumps({"model": model, "pair_id": pid, "role": role, **out}) + "\n")
        c, u = record(model, pid, role, out)
        spent += u.get("cost", 0) or 0
        if "Key limit exceeded" in json.dumps(c.get("error")) or (max_cost is not None and spent >= max_cost):
            if not stopped:
                stopped = True
                print(f"STOPPING at reported cost {spent:.3f}", flush=True)
                for f in futs:
                    f.cancel()

rows = []
for pout, pin, m in models:
    per = {}
    for pid in pair_ids:
        cs = [calls.get((m, pid, r)) for r in ROLES]
        if any(c is None or c["http"] != 200 for c in cs):
            per[pid] = None  # not run or refused: not graded
        else:
            per[pid] = {"correct": all(c["correct"] for c in cs), "outcomes": [c["outcome"] for c in cs],
                        "cut_off": any(c["finish"] == "length" for c in cs)}
    graded = [v for v in per.values() if v]
    rows.append({"model": m, "price_in": pin, "price_out": pout, "pairs_graded": len(graded),
                 "pairs_correct": sum(v["correct"] for v in graded), "per_pair": per,
                 "cost": sum(c["cost"] for k, c in calls.items() if k[0] == m),
                 "tokens_out": sum(c["tokens_out"] for k, c in calls.items() if k[0] == m)})
(outdir / "score.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
full = [r for r in rows if r["pairs_graded"] == len(pair_ids)]
print(f"saved {outdir / 'score.jsonl'}: {len(full)} of {len(rows)} models graded on all pairs; reported cost {spent:.3f}")
