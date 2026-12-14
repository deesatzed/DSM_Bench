"""Stress ladder case set (DECISIONS.md D9). One dial raised per setting; M_mid and M_top raise several.

Settings sharing venues=3, constraints=3 reuse the same worlds for the same k, so their
results are directly comparable. Writes cases/stress_v1/{public,truth}/<id>.json and pairs.json.
Usage: python3 scripts/make_stress.py [pairs_per_setting] [v1|v2|v3|v3b|v3c] [start_world]
  v2 = structural difficulty: add-ons, a linked second room, budget interactions.
  v3 = v2 under rules version 2 (D13).
"""
import copy, hashlib, json, pathlib, random, sys, collections
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from pairbench.recovery.world import make_twin, feasible_venues, feasible_plans
from pairbench.recovery.prose import pick_echo
from pairbench.recovery.stress import (generate_stress, render_stress, failing_field, fields_for, c1_params,
                                       CONSTRAINTS, POOL, TEXT_FIELDS)

CASES = pathlib.Path(__file__).resolve().parent.parent / "cases"
BASE = dict(venues=3, constraints=3, stack=1, distractors=0, planted=False, decisive=None, pool=POOL,
            addons=False, split=False, free_field=False, rules=1)
SETTINGS = {
    "S0_base": {},
    "V10_venues": dict(venues=10),
    "V30_venues": dict(venues=30),
    "D20_distractors": dict(distractors=20),
    "D60_distractors": dict(distractors=60),
    "K3_stacked": dict(stack=3),
    "K6_stacked": dict(stack=6),
    "J2_joint": dict(venues=4, constraints=2),
    "J3_joint": dict(venues=5, constraints=3),
    "J5_joint": dict(venues=7, constraints=5),
    "R_C1_price_arith": dict(decisive="C1_price_arith"),
    "R_C2_time_arith": dict(decisive="C2_time_arith"),
    "R_C3_multihop": dict(decisive="C3_multihop"),
    "R_C7_conflict": dict(decisive="C7_conflict"),
    "M_mid": dict(venues=10, constraints=5, stack=3, distractors=20),
    "M_top": dict(venues=30, constraints=5, stack=6, distractors=60, planted=True, pool=POOL + ["C1_price_arith"]),
}
X = dict(constraints=5, addons=True, split=True, free_field=True)
SETTINGS_V2 = {
    "X1_addons": dict(venues=7, constraints=5, addons=True, free_field=True),
    "X2_split": dict(venues=7, **X),
    "X3_split_mid": dict(venues=12, stack=3, distractors=20, **X),
    "X4_split_top": dict(venues=30, stack=6, distractors=60, planted=True, pool=POOL + ["C1_price_arith"], **X),
}
# v3 (D13): the v2 settings under rules version 2 (a ramp fixes entrance steps only; every case
# states every rule). Same dials, so v2 and v3 differ only in the rules.
SETTINGS_V3 = {k.replace("X", "Y", 1): dict(v, rules=2) for k, v in SETTINGS_V2.items()}
ALL = {**SETTINGS, **SETTINGS_V2, **SETTINGS_V3}
ROTATE = ["step_free_end", "capacity", "avail_end"]


def cfg_of(setting):
    return {**BASE, **ALL[setting]}


def choose_decisive(cfg, k, rng):
    have_lift = "step_free" in CONSTRAINTS[cfg["constraints"]]
    usable = lambda f: f != "step_free_end" or have_lift
    if cfg["decisive"]:
        fields = [f for f in fields_for(cfg["decisive"]) if usable(f)]
        return cfg["decisive"], fields[k % len(fields)]
    fields = [f for f in ROTATE if usable(f)]
    field = fields[k % len(fields)]
    comp = rng.choice([c for c in cfg["pool"] if field in fields_for(c)])
    return comp, field


def build_pair(setting, k):
    cfg = cfg_of(setting)
    rng = random.Random(f"{setting}-{k}")
    comp, field = choose_decisive(cfg, k, rng)
    seed = k
    while True:
        base = generate_stress(seed, cfg["venues"], cfg["constraints"], addons=cfg["addons"], split=cfg["split"],
                               rules=cfg["rules"])
        (winner,) = feasible_venues(base)
        deciding = {"venue": winner, "field": field}
        echo = pick_echo(base, deciding, seed)
        try:
            if comp == "C7_conflict":
                marked = copy.deepcopy(base)
                next(v for v in marked.venues if v.id == echo).unconfirmed.append(field)
                if feasible_venues(marked) != {winner}:
                    raise RuntimeError("echo conflict changes the answer")
                base = marked
                twin, fact = make_twin(base, seed, fields=[field], mode="hedge")
            elif cfg["free_field"]:
                twin, fact = make_twin(base, seed)
                field = deciding["field"] = fact["field"]
                fits = [c for c in cfg["pool"] if field in fields_for(c)]
                comp = rng.choice(fits) if fits else "plain"
                echo = pick_echo(base, deciding, seed)
            else:
                twin, fact = make_twin(base, seed, fields=[field])
        except RuntimeError:
            seed += 1000
            continue
        break
    eff = base.effective_venues()
    params = lambda c, vid, f: c1_params(eff[vid].cost, base.event.attendees, rng) if c == "C1_price_arith" else {}
    slots = [{"venue": winner, "field": field, "component": comp, "role": "deciding", "params": params(comp, winner, field)},
             {"venue": echo, "field": field, "component": comp, "role": "echo", "params": params(comp, echo, field)}]
    # extra stacked facts: near misses' failing facts, then the winner's other facts, then any other fact
    used = {(winner, field), (echo, field)}
    near = [(vid, failing_field(base, vid)) for vid in sorted(eff) if vid != winner]
    near = [x for x in near if x[1] and x not in used]
    rng.shuffle(near)
    own = [(winner, f) for f in TEXT_FIELDS if (winner, f) not in used
           and (f != "step_free_end" or "step_free" in CONSTRAINTS[cfg["constraints"]])]
    rng.shuffle(own)
    lift = "step_free" in CONSTRAINTS[cfg["constraints"]]
    rest = [(vid, f) for vid in sorted(eff) if vid != winner for f in TEXT_FIELDS
            if (vid, f) not in used and (vid, f) not in near and (f != "step_free_end" or lift)]
    rng.shuffle(rest)
    used_comps = {comp}
    for vid, f in near + own + rest:
        if len(slots) - 1 >= cfg["stack"]:      # the echo does not count toward the stack
            break
        options = [c for c in cfg["pool"] if f in fields_for(c) and c not in used_comps]
        if not options:
            continue
        c = rng.choice(options)
        used_comps.add(c)
        slots.append({"venue": vid, "field": f, "component": c, "role": "stacked", "params": params(c, vid, f)})
    planted = rng.choice([v for v in sorted(eff) if v != winner]) if cfg["planted"] else None
    plan = {"slots": slots, "distractors": cfg["distractors"], "planted": planted, "addons": cfg["addons"]}
    return base, twin, fact, plan, seed


def case_id(case, setting):
    blob = json.dumps({"c": case.to_dict(), "s": setting}, sort_keys=True).encode()
    return "st-" + hashlib.sha256(blob).hexdigest()[:10]


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    version = sys.argv[2] if len(sys.argv) > 2 else "v1"
    start = int(sys.argv[3]) if len(sys.argv) > 3 else 0       # first world index (new items for confirmation)
    ROOT = CASES / f"stress_{version}"
    if version in ("v3b", "v3c"):   # D21/D23: new hard items (Y3, Y4 only), worlds start..start+n-1, never used before
        settings = {k: v for k, v in SETTINGS_V3.items() if k.startswith(("Y3", "Y4"))}
    else:
        settings = {"v1": SETTINGS, "v2": SETTINGS_V2, "v3": SETTINGS_V3}[version]
    for sub in ("public", "truth"):
        (ROOT / sub).mkdir(parents=True, exist_ok=True)
    pairs, stats = [], collections.Counter()
    for setting in settings:
        for k in range(start, start + n):
            base, twin, fact, plan, seed = build_pair(setting, k)
            ids = []
            for case in (base, twin):
                pub = render_stress(case, plan, seed)
                cid = case_id(case, setting)
                pub["case_id"] = cid
                (ROOT / "public" / f"{cid}.json").write_text(json.dumps(pub, indent=2))
                (ROOT / "truth" / f"{cid}.json").write_text(json.dumps(
                    {"case": case.to_dict(), "setting": setting, "plan": plan,
                     "feasible_plans": feasible_plans(case)}, indent=2))
                ids.append(cid)
            pairs.append({"pair_id": f"{setting}-w{k}", "setting": setting, "world": k,
                          "component": plan["slots"][0]["component"],
                          "stacked": [s["component"] for s in plan["slots"] if s["role"] == "stacked"],
                          "workable_case": ids[0], "escalate_case": ids[1], "decisive_fact": fact,
                          "settings": {k2: v for k2, v in cfg_of(setting).items() if k2 != "pool"}})
            stats[setting] += 1
    (ROOT / "pairs.json").write_text(json.dumps(pairs, indent=2, default=str))
    print(f"{len(pairs)} pairs, {2 * len(pairs)} cases, {len(stats)} settings -> {ROOT}")


if __name__ == "__main__":
    main()
