"""Build a matched-pair case set for disrupted-plan recovery.

Writes:
  cases/recovery_v0/public/<case_id>.json   what the system under test sees
  cases/recovery_v0/truth/<case_id>.json    full world + feasible plans (graders only)
  cases/recovery_v0/pairs.json              pair id -> two case ids + the decisive fact
Usage: python3 scripts/make_cases.py [pairs_per_tier]
"""
import json, pathlib, sys, collections
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from pairbench.recovery.world import generate_case, make_twin, feasible_plans
from pairbench.recovery.render import render

ROOT = pathlib.Path(__file__).resolve().parent.parent / "cases" / "recovery_v0"
n = int(sys.argv[1]) if len(sys.argv) > 1 else 20
(ROOT / "public").mkdir(parents=True, exist_ok=True)
(ROOT / "truth").mkdir(parents=True, exist_ok=True)

pairs, stats = [], collections.Counter()
for tier in (1, 2, 3):
    for seed in range(n):
        base = generate_case(tier, seed)
        twin, decisive = make_twin(base, seed)
        ids = []
        for case in (base, twin):
            pub = render(case)
            cid = pub["case_id"]
            (ROOT / "public" / f"{cid}.json").write_text(json.dumps(pub, indent=2))
            (ROOT / "truth" / f"{cid}.json").write_text(json.dumps(
                {"case": case.to_dict(), "feasible_plans": feasible_plans(case)}, indent=2))
            ids.append(cid)
        plan = feasible_plans(base)
        pairs.append({"pair_id": f"t{tier}-s{seed}", "tier": tier, "workable_case": ids[0],
                      "escalate_case": ids[1], "decisive_fact": decisive})
        stats[f"tier{tier} decisive={decisive['field']}"] += 1
        stats[f"tier{tier} decisive_in={decisive['where']}"] += 1
        stats[f"tier{tier} winner_needs_addon={all(p[1] for p in plan)}"] += 1
(ROOT / "pairs.json").write_text(json.dumps(pairs, indent=2))
print(f"{len(pairs)} pairs, {2 * len(pairs)} cases -> {ROOT}")
for k in sorted(stats):
    print(f"  {k}: {stats[k]}")
