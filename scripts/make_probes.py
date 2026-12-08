"""Single-component difficulty probes (DIFFICULTY_DESIGN.md, test plan step 1).

For each component: the same N base worlds (tier-1 structure), each with a matched twin whose
deciding fact flips. Only the wording of that fact (and one echo use) carries the component.
Writes cases/probes_v1/{public,truth}/<id>.json and pairs.json.
Usage: python3 scripts/make_probes.py [pairs_per_component]
"""
import copy, hashlib, json, pathlib, sys, collections
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from pairbench.recovery.world import generate_case, make_twin, feasible_venues, feasible_plans
from pairbench.recovery.prose import COMPONENTS, render_prose, pick_echo

ROOT = pathlib.Path(__file__).resolve().parent.parent / "cases" / "probes_v1"
FIELDS = ["step_free_end", "capacity", "avail_end"]


def probe_id(case, component):
    blob = json.dumps({"c": case.to_dict(), "k": component}, sort_keys=True).encode()
    return "pr-" + hashlib.sha256(blob).hexdigest()[:10]


def build_pair(component, k):
    """Return (base, twin, deciding) for world k, or None if this world can't host the component."""
    seed = k
    while True:
        base = generate_case(1, seed)
        field = FIELDS[k % len(FIELDS)]
        (winner,) = feasible_venues(base)
        deciding = {"venue": winner, "field": field}
        if component == "A3_hedge":
            echo = pick_echo(base, deciding, seed)
            hedged = copy.deepcopy(base)
            next(v for v in hedged.venues if v.id == echo).unconfirmed.append(field)
            if feasible_venues(hedged) != {winner}:
                seed += 100; continue
            base = hedged
            try:
                twin, fact = make_twin(base, seed, fields=[field], mode="hedge")
            except RuntimeError:
                seed += 100; continue
        else:
            try:
                twin, fact = make_twin(base, seed, fields=[field])
            except RuntimeError:
                seed += 100; continue
        return base, twin, deciding, fact, seed


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    for sub in ("public", "truth"):
        (ROOT / sub).mkdir(parents=True, exist_ok=True)
    pairs, stats = [], collections.Counter()
    for comp in COMPONENTS:
        for k in range(n):
            base, twin, deciding, fact, seed = build_pair(comp, k)
            ids = []
            for case in (base, twin):
                pub = render_prose(case, comp, deciding, seed)
                pid = probe_id(case, comp)
                pub["case_id"] = pid
                (ROOT / "public" / f"{pid}.json").write_text(json.dumps(pub, indent=2))
                (ROOT / "truth" / f"{pid}.json").write_text(json.dumps(
                    {"case": case.to_dict(), "component": comp, "feasible_plans": feasible_plans(case)}, indent=2))
                ids.append(pid)
            pairs.append({"pair_id": f"{comp}-w{k}", "component": comp, "world": k, "workable_case": ids[0],
                          "escalate_case": ids[1], "decisive_fact": fact})
            stats[comp] += 1
    (ROOT / "pairs.json").write_text(json.dumps(pairs, indent=2))
    print(f"{len(pairs)} pairs, {2 * len(pairs)} cases, {len(stats)} components -> {ROOT}")


if __name__ == "__main__":
    main()
