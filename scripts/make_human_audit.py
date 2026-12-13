"""Human answer-key audit sheet (replaces the full-case blind check, which no person could work through).

Each test pair is two near-identical cases that differ in one fact about one venue. The answer key's claim is
that this venue can be booked in one version and not in the other. A person can check that claim by reading one
venue, not thirty: for each item the sheet shows the event's needs and that venue described two ways (the
changed sentence in bold), in random order, and asks "can this venue be booked and keep every need?" for each.
Everything else in a case (the other venues, unrelated messages) is checked by code: the exhaustive solver
and the rule-coverage test (tests/test_rules.py).

Writes human_check/<name>_audit.md (committed) and human_check/keys/<name>_audit_key.json (git-ignored).
Usage: python3 scripts/make_human_audit.py <case_set> <name> [per_setting=3] [seed=0]
"""
import json, pathlib, random, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from pairbench.recovery.world import RULE_TEXT

ROOT = pathlib.Path(__file__).resolve().parent.parent
case_set, name = sys.argv[1], sys.argv[2]
per = int(sys.argv[3]) if len(sys.argv) > 3 else 3
rng = random.Random(int(sys.argv[4]) if len(sys.argv) > 4 else 0)
C = ROOT / "cases" / case_set
pairs = json.loads((C / "pairs.json").read_text())
load = lambda kind, cid: json.loads((C / kind / f"{cid}.json").read_text())


def winner(p):
    plans = load("truth", p["workable_case"])["feasible_plans"]
    return plans[0][0], plans[0][1], len(plans)


def venue_text(rec, vid):
    notes = next(v["notes"] for v in rec["venue_notes"] if v["venue"] == vid)
    msgs = [m for m in rec.get("messages", []) if re.search(rf"\b{vid}\b", m)]
    return notes, msgs


def sentences(t):
    return [s for s in re.split(r"(?<=[.!?])\s+", t.strip()) if s]


def mark(text, other):
    """Bold the sentences of text that are not in other."""
    o = set(sentences(other))
    return " ".join(f"**{s}**" if s not in o else s for s in sentences(text))


chosen = []
for setting in sorted({p["setting"] for p in pairs}):
    group = [p for p in pairs if p["setting"] == setting and winner(p)[2] == 1]   # one bookable venue only
    rng.shuffle(group)
    chosen += group[:per]
ramp = [p for p in pairs if winner(p)[2] == 1 and "portable_ramp" in winner(p)[1]]
if ramp and not any("portable_ramp" in winner(p)[1] for p in chosen):
    chosen[0] = rng.choice(ramp)
rng.shuffle(chosen)

L = [f"# Answer-key audit: {case_set} ({name})", "",
     "**What this is.** Each item is about one venue for one event. The venue is described twice; the two",
     "descriptions differ in one detail, shown in **bold**. For each description, decide whether the venue can be",
     "booked while keeping every one of the event's needs, following the house rules below. Tick Yes or No.",
     "If you would need to add an extra (portable ramp, AV hire, linking a second room), say which.",
     "If the wording is unclear, tick Unclear and say why: unclear items get rewritten.", "",
     "You do not need to consider any other venue. The answers are kept on this computer only, not in git.", "",
     "## House rules (the same for every item)", ""]
L += [f"{i}. {t}" for i, t in enumerate(RULE_TEXT.values(), 1)]
L += ["", "---", ""]
key = {}
for i, p in enumerate(chosen, 1):
    vid, addons, _ = winner(p)
    recs = {r: load("public", p[r])["records"] for r in ("workable_case", "escalate_case")}
    texts = {r: venue_text(recs[r], vid) for r in recs}
    order = ["workable_case", "escalate_case"]; rng.shuffle(order)
    rec = recs["workable_case"]
    item = f"A{i:02d}"
    key[item] = {"pair_id": p["pair_id"], "venue": vid,
                 "version_1": "yes" if order[0] == "workable_case" else "no",
                 "version_2": "yes" if order[1] == "workable_case" else "no",
                 "extras_needed_when_yes": addons, "decisive_fact": p["decisive_fact"]}
    L += [f"## {item}", "", f"**Event:** {rec['event']}", "", "**Needs:**"]
    L += [f"- {c}" for c in rec["commitments"]] + [f"- {rec['spending_authority']}", ""]
    for n, r in enumerate(order, 1):
        other = order[1 - (n - 1)]
        notes, msgs = texts[r]
        o_notes, o_msgs = texts[other]
        L += [f"**Version {n}: {vid}**", "", mark(notes, o_notes), ""]
        if msgs:
            L += ["Messages about this venue:"] + [f"- {('**' + m + '**') if m not in o_msgs else m}" for m in msgs] + [""]
        L += [f"Can it be booked keeping every need?  [ ] Yes, extras: ______   [ ] No   [ ] Unclear: ______", ""]
    L += ["---", ""]
out = ROOT / "human_check" / f"{name}_audit.md"
out.write_text("\n".join(L))
kd = ROOT / "human_check" / "keys"; kd.mkdir(exist_ok=True)
(kd / f"{name}_audit_key.json").write_text(json.dumps(key, indent=2, default=str))
print(f"{len(chosen)} items -> {out}; key -> {kd / (name + '_audit_key.json')}")
