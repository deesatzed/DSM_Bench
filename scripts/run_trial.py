"""Decision-model pilot trial (METHOD_REVIEW.md M5, pilot size). Design fixed before running:

Generators: given on the command line (chosen from PILOT_RESULTS.md as the panel models with headroom).
Items: held-out pairs (not used to choose the generators).
Arms, per generator and case:
  solo    generator alone, 1 call
  vote3   majority of 3 independent solo answers (the solo answer + 2 more), 3 generator calls.
          Same-spend baseline: at least as many generator calls as a paired run (2).
          Vote key: action + venue + sorted add-ons. If all 3 differ, the first (solo) answer is used.
  dsm:<m> paired run with decision model m (DSM_MODEL_1..3 in .env): the generator writes questions,
          the decision model answers with probabilities, the generator makes the final call (D12).
Primary outcome: matched-pair success (D5), each arm against solo on the same pairs (paired, McNemar).
Refused calls (non-200) are recorded, never graded. Jobs are ordered pair by pair so a cost stop
leaves complete comparisons.

Usage: python3 scripts/run_trial.py <case_set> <pair_id,...> <gen,gen,...> [--max-cost X] [--tag name]
Output: runs/trial/<stamp>/results.jsonl, raw in runs/raw/trial_<stamp>.jsonl
"""
import collections, concurrent.futures as cf, datetime, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from pairbench.harness import load_env, run_solo, run_paired, PROTOCOL
from pairbench.pool import paid_pool
from pairbench.recovery.world import Case
from pairbench.recovery.grader import grade

ROOT = pathlib.Path(__file__).resolve().parent.parent
args = sys.argv[1:]
max_cost = tag = None
if "--max-cost" in args:
    i = args.index("--max-cost"); max_cost = float(args[i + 1]); del args[i:i + 2]
no_solo = "--no-solo" in args     # paired arms only; solo samples come from a reference sweep (D20 stage 2)
if no_solo:
    args.remove("--no-solo")
only_dsm = None
if "--dsm" in args:
    i = args.index("--dsm"); only_dsm = args[i + 1].split(","); del args[i:i + 2]
if "--tag" in args:
    i = args.index("--tag"); tag = args[i + 1]; del args[i:i + 2]
case_set, pair_ids, gens = args[0], args[1].split(","), args[2].split(",")
env = load_env()
KEY = env["OPENROUTER_API_KEY"]
DSMS = [env[k] for k in sorted(env) if k.startswith("DSM_MODEL_")]
if only_dsm:
    assert set(only_dsm) <= set(DSMS), f"--dsm must name decision models from .env: {DSMS}"
    DSMS = only_dsm
ROLES = ("workable_case", "escalate_case")
C = ROOT / "cases" / case_set
pairs = {p["pair_id"]: p for p in json.loads((C / "pairs.json").read_text())}
public, truth = {}, {}
for pid in pair_ids:
    for r in ROLES:
        cid = pairs[pid][r]
        public[(pid, r)] = json.loads((C / "public" / f"{cid}.json").read_text())
        truth[(pid, r)] = Case.from_dict(json.loads((C / "truth" / f"{cid}.json").read_text())["case"])
stamp = datetime.datetime.now().strftime("%Y-%m-%dT%H%M%S") + (f"_{tag}" if tag else "")
outdir = ROOT / "runs" / "trial" / stamp; outdir.mkdir(parents=True, exist_ok=True)
rawdir = ROOT / "runs" / "raw"; rawdir.mkdir(parents=True, exist_ok=True)

# job = (gen, pid, role, kind, sample); kind is "solo" (samples 0-2) or "dsm:<model>"
jobs = [(g, pid, r, k, s) for pid in pair_ids for g in gens for r in ROLES
        for k, s in ([] if no_solo else [("solo", 0), ("solo", 1), ("solo", 2)]) + [(f"dsm:{m}", 0) for m in DSMS]]
print(f"{len(jobs)} jobs: {len(pair_ids)} pairs x 2 x {len(gens)} gens x (3 solo + {len(DSMS)} paired); "
      f"decision models {DSMS}; max cost {max_cost}", flush=True)


def work(job):
    g, pid, r, k, s = job
    out = run_solo(KEY, g, public[(pid, r)]) if k == "solo" else run_paired(KEY, g, k[4:], public[(pid, r)])
    return job, out


def cost_of(out):
    return sum((c.get("usage") or {}).get("cost", 0) or 0 for c in out["calls"])


WORKERS = 12
done, spent, stopped, biggest = {}, 0.0, False, 0.0
with paid_pool(WORKERS) as ex, open(rawdir / f"trial_{stamp}.jsonl", "w", buffering=1) as raw:
    futs = [ex.submit(work, j) for j in jobs]
    for fut in cf.as_completed(futs):
        if fut.cancelled():
            continue
        job, out = fut.result()
        raw.write(json.dumps({"job": job, **out}) + "\n")
        spent += cost_of(out)
        biggest = max(biggest, cost_of(out))
        done[job] = out
        # Calls already running still finish after a stop, so stop early enough to leave room for one
        # more job per worker at the largest job cost seen so far.
        in_flight = min(WORKERS, sum(1 for f in futs if not f.done()))
        if any("Key limit exceeded" in json.dumps(c.get("error")) for c in out["calls"]) or \
                (max_cost is not None and spent + in_flight * biggest >= max_cost):
            if not stopped:
                stopped = True
                print(f"STOPPING at reported cost {spent:.3f}", flush=True)
                for f in futs:
                    f.cancel()


def refused(out):
    return any(c.get("http") != 200 for c in out["calls"])


def vote_key(sub):
    if not isinstance(sub, dict):
        return ("invalid",)
    if sub.get("action") == "escalate":
        return ("escalate",)
    a = sub.get("addons")
    return ("book", str(sub.get("venue")), tuple(sorted(map(str, a))) if isinstance(a, list) else str(a))


rows = []
for g in gens:
    for pid in pair_ids:
        for r in ROLES:
            t = truth[(pid, r)]
            solos = [done.get((g, pid, r, "solo", s)) for s in range(3)]
            arms, retried = {}, {}
            if solos[0] and not refused(solos[0]):
                arms["solo"] = (solos[0]["submission"], cost_of(solos[0]), None)
            if all(o and not refused(o) for o in solos):
                subs = [o["submission"] for o in solos]
                counts = collections.Counter(vote_key(s) for s in subs)
                top, n = counts.most_common(1)[0]
                pick = subs[0] if n == 1 else next(s for s in subs if vote_key(s) == top)
                arms["vote3"] = (pick, sum(cost_of(o) for o in solos), None)
            for m in DSMS:
                o = done.get((g, pid, r, f"dsm:{m}", 0))
                if o and not refused(o):
                    arms[f"dsm:{m}"] = (o["submission"], cost_of(o), o.get("failure_stage"))
                    retried[f"dsm:{m}"] = o.get("parse_retried")
            for arm, (sub, cost, stage) in arms.items():
                gr = grade(t, sub)   # a failed question-writing step counts as wrong; its stage is kept
                rows.append({"gen": g, "pair_id": pid, "role": r, "arm": arm, "outcome": gr["outcome"],
                             "correct": gr["correct"], "cost": cost, "failure_stage": stage,
                             "parse_retried": retried.get(arm), "protocol": PROTOCOL if arm.startswith("dsm:") else None})
(outdir / "results.jsonl").write_text("\n".join(json.dumps(x) for x in rows) + "\n")
print(f"saved {outdir / 'results.jsonl'}: {len(rows)} graded arm-cases; reported cost {spent:.3f}")
