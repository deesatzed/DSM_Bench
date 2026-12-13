"""Reference sweep, solo arm (D20). Every generator answers every case alone, N independent samples.

Jobs are ordered sample by sample, and within a sample pair index by pair index with the four settings
interleaved (w0 of Y1..Y4, then w1, ...). A cost stop therefore leaves every model graded on the same
balanced set of pairs, instead of leaving the last models or the hardest setting unreached.
Refused calls (non-200) are recorded, never graded. Calls already running finish after a stop, so the stop
leaves room for one more job per worker at the largest job cost seen so far.

Usage: python3 scripts/run_sweep.py <case_set> <models.txt> <samples> [--max-cost X] [--tag name]
                                     [--pairs id,id,...] [--resume raw.jsonl]
Output: runs/sweep/<stamp>/results.jsonl (one row per graded case), raw in runs/raw/sweep_<stamp>.jsonl
"""
import concurrent.futures as cf, datetime, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from pairbench.harness import load_env, run_solo, GEN_MAX_TOKENS
from pairbench.pool import paid_pool
from pairbench.recovery.world import Case
from pairbench.recovery.grader import grade

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORKERS = 12
args = sys.argv[1:]
opt = {}
for name in ("--max-cost", "--tag", "--pairs", "--resume"):
    if name in args:
        i = args.index(name); opt[name] = args[i + 1]; del args[i:i + 2]
case_set, models_file, samples = args[0], args[1], int(args[2])
max_cost = float(opt["--max-cost"]) if "--max-cost" in opt else None
models = [l.split()[0] for l in pathlib.Path(models_file).read_text().splitlines()
          if l.strip() and not l.startswith("#")]
env = load_env()
KEY = env["OPENROUTER_API_KEY"]
ROLES = ("workable_case", "escalate_case")
C = ROOT / "cases" / case_set
pairs = {p["pair_id"]: p for p in json.loads((C / "pairs.json").read_text())}
pair_ids = opt["--pairs"].split(",") if "--pairs" in opt else list(pairs)


def order_key(pid):          # "Y3_split_mid-w12" -> (12, "Y3_split_mid")
    setting, w = pid.rsplit("-w", 1)
    return int(w), setting


pair_ids.sort(key=order_key)
public, truth = {}, {}
for pid in pair_ids:
    for r in ROLES:
        cid = pairs[pid][r]
        public[(pid, r)] = json.loads((C / "public" / f"{cid}.json").read_text())
        truth[(pid, r)] = Case.from_dict(json.loads((C / "truth" / f"{cid}.json").read_text())["case"])

done = {}
if "--resume" in opt:
    for line in open(opt["--resume"]):
        o = json.loads(line)
        if all(c.get("http") == 200 for c in o["calls"]):   # refused calls are retried on resume
            done[tuple(o["job"])] = o
stamp = datetime.datetime.now().strftime("%Y-%m-%dT%H%M%S") + (f"_{opt['--tag']}" if "--tag" in opt else "")
outdir = ROOT / "runs" / "sweep" / stamp; outdir.mkdir(parents=True, exist_ok=True)
rawdir = ROOT / "runs" / "raw"; rawdir.mkdir(parents=True, exist_ok=True)

jobs = [(g, pid, r, s) for s in range(samples) for pid in pair_ids for g in models for r in ROLES]
done = {j: o for j, o in done.items() if j in set(jobs)}   # resumed rows outside this run's jobs are ignored
todo = [j for j in jobs if j not in done]
print(f"{len(jobs)} jobs ({len(models)} models x {len(pair_ids)} pairs x 2 x {samples} samples), "
      f"{len(done)} already done, {len(todo)} to run; max_tokens {GEN_MAX_TOKENS}; max cost {max_cost}", flush=True)


def work(job):
    g, pid, r, s = job
    return job, run_solo(KEY, g, public[(pid, r)])


def cost_of(out):
    return sum((c.get("usage") or {}).get("cost", 0) or 0 for c in out["calls"])


spent, biggest, stopped = 0.0, 0.0, False
with paid_pool(WORKERS) as ex, open(rawdir / f"sweep_{stamp}.jsonl", "w", buffering=1) as raw:
    for o in done.values():                       # carry resumed rows into this run's raw file
        raw.write(json.dumps(o) + "\n")
    futs = [ex.submit(work, j) for j in todo]
    for fut in cf.as_completed(futs):
        if fut.cancelled():
            continue
        job, out = fut.result()
        raw.write(json.dumps({"job": job, **out}) + "\n")
        c = cost_of(out); spent += c; biggest = max(biggest, c)
        done[job] = out
        in_flight = min(WORKERS, sum(1 for f in futs if not f.done()))
        if any("Key limit exceeded" in json.dumps(x.get("error")) for x in out["calls"]) or \
                (max_cost is not None and spent + in_flight * biggest >= max_cost):
            if not stopped:
                stopped = True
                print(f"STOPPING at reported cost {spent:.3f} ({in_flight} running)", flush=True)
                for f in futs:
                    f.cancel()

rows = []
for (g, pid, r, s), out in done.items():
    if any(c.get("http") != 200 for c in out["calls"]):
        continue
    call = out["calls"][0]
    gr = grade(truth[(pid, r)], out["submission"])
    rows.append({"gen": g, "pair_id": pid, "setting": pid.rsplit("-w", 1)[0], "role": r, "sample": s,
                 "outcome": gr["outcome"], "correct": gr["correct"], "cost": cost_of(out),
                 "finish": call.get("finish_reason"),
                 "tokens_out": (call.get("usage") or {}).get("completion_tokens")})
(outdir / "results.jsonl").write_text("".join(json.dumps(x) + "\n" for x in rows))
print(f"saved {outdir / 'results.jsonl'}: {len(rows)} graded cases; reported cost this run {spent:.3f}")
