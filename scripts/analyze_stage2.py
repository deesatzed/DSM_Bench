"""D20 stage 2: decision-model test, combining reference-sweep solo samples with paired runs.

Arms, per generator, on pairs graded in every arm for that generator:
  solo   sweep sample 0
  solo1  sweep sample 1 (a second solo answer: shows how much solo alone moves between runs)
  vote3  majority of sweep samples 0-2 (same rule as run_trial.py: action + venue + sorted add-ons;
         if all three differ, sample 0 is used)
  dsm:m  paired run (run_trial.py --no-solo)
Each arm against solo: pairs right, discordant pairs, exact McNemar p.

Usage: python3 scripts/analyze_stage2.py <sweep_raw.jsonl>[,more] <trial results.jsonl> <case_set>
"""
import collections, json, math, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from pairbench.recovery.world import Case
from pairbench.recovery.grader import grade

ROOT = pathlib.Path(__file__).resolve().parent.parent
raw_files, trial_file, case_set = sys.argv[1].split(","), sys.argv[2], sys.argv[3]
C = ROOT / "cases" / case_set
pairs = {p["pair_id"]: p for p in json.loads((C / "pairs.json").read_text())}
trial = [json.loads(l) for l in open(trial_file)]
gens = sorted({r["gen"] for r in trial})
pids = sorted({r["pair_id"] for r in trial})
truth = {}
for pid in pids:
    for r in ("workable_case", "escalate_case"):
        cid = pairs[pid][r]
        truth[(pid, r)] = Case.from_dict(json.loads((C / "truth" / f"{cid}.json").read_text())["case"])

sub = {}                                   # (gen, pid, role, sample) -> submission, refused calls dropped
cost = collections.Counter()
for f in raw_files:
    for line in open(f):
        o = json.loads(line)
        g, pid, r, s = o["job"]
        if g in gens and (pid, r) in truth and all(c.get("http") == 200 for c in o["calls"]):
            sub[(g, pid, r, s)] = o["submission"]
            cost[(g, "solo_call")] += sum((c.get("usage") or {}).get("cost", 0) or 0 for c in o["calls"])


def vote_key(s):
    if not isinstance(s, dict):
        return ("invalid",)
    if s.get("action") == "escalate":
        return ("escalate",)
    a = s.get("addons")
    return ("book", str(s.get("venue")), tuple(sorted(map(str, a))) if isinstance(a, list) else str(a))


right = {}                                 # (gen, arm, pid, role) -> correct
for g in gens:
    for (pid, r), t in truth.items():
        if (g, pid, r, 0) in sub:
            right[(g, "solo", pid, r)] = grade(t, sub[(g, pid, r, 0)])["correct"]
        if (g, pid, r, 1) in sub:
            right[(g, "solo1", pid, r)] = grade(t, sub[(g, pid, r, 1)])["correct"]
        if all((g, pid, r, s) in sub for s in range(3)):
            subs = [sub[(g, pid, r, s)] for s in range(3)]
            top, n = collections.Counter(vote_key(x) for x in subs).most_common(1)[0]
            pick = subs[0] if n == 1 else next(x for x in subs if vote_key(x) == top)
            right[(g, "vote3", pid, r)] = grade(t, pick)["correct"]
trial_cost = collections.Counter()
stages = collections.Counter()
for row in trial:
    right[(row["gen"], row["arm"], row["pair_id"], row["role"])] = row["correct"]
    trial_cost[(row["gen"], row["arm"])] += row["cost"]
    if row.get("failure_stage"):
        stages[(row["gen"], row["failure_stage"])] += 1


def pair_ok(g, arm, pid):
    a, b = right.get((g, arm, pid, "workable_case")), right.get((g, arm, pid, "escalate_case"))
    return None if a is None or b is None else (a and b)


def mcnemar(b, c):
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


for g in gens:
    arms = ["solo", "solo1", "vote3"] + sorted({a for (gg, a, _, _) in right if gg == g and a.startswith("dsm:")})
    print(f"\n{g}")
    print(f"  {'arm':28s} pairs right   arm-only / solo-only   p(McNemar)   paired-run cost")
    for arm in arms:
        both = [p for p in pids if pair_ok(g, arm, p) is not None and pair_ok(g, "solo", p) is not None]
        k = sum(pair_ok(g, arm, p) for p in both)
        b = sum(pair_ok(g, arm, p) and not pair_ok(g, "solo", p) for p in both)
        c = sum(pair_ok(g, "solo", p) and not pair_ok(g, arm, p) for p in both)
        tc = f"{trial_cost[(g, arm)]:.3f}" if arm.startswith("dsm:") else ""
        print(f"  {arm:28s} {k:3d}/{len(both):<3d}       {b:3d} / {c:<3d}            {mcnemar(b, c):.3f}        {tc}")
    fs = {k[1]: v for k, v in stages.items() if k[0] == g}
    if fs:
        print("  paired runs failed before the final call, by stage:", fs)
