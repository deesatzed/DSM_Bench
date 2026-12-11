"""Blind human check sheet (D10, METHOD_REVIEW.md M2) from a case set.

Picks `per` pairs per setting and one twin of each at random, always including at least one case whose
answer needs a portable ramp (the D13 rule) when the set has one. Writes human_check/<name>_cases.md
(committed) and human_check/keys/<name>_key.json (git-ignored, so the key is never public).
Usage: python3 scripts/make_human_check.py <case_set> <name> [per=2] [seed=0]
"""
import json, pathlib, random, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from pairbench.recovery.world import Case, feasible_plans

ROOT = pathlib.Path(__file__).resolve().parent.parent
case_set, name = sys.argv[1], sys.argv[2]
per = int(sys.argv[3]) if len(sys.argv) > 3 else 2
rng = random.Random(int(sys.argv[4]) if len(sys.argv) > 4 else 0)
C = ROOT / "cases" / case_set
pairs = json.loads((C / "pairs.json").read_text())
truth = lambda cid: json.loads((C / "truth" / f"{cid}.json").read_text())
needs_ramp = lambda p: all("portable_ramp" in a for _, a in feasible_plans(Case.from_dict(truth(p["workable_case"])["case"])))

chosen = []
for setting in sorted({p["setting"] for p in pairs}):
    group = [p for p in pairs if p["setting"] == setting]
    rng.shuffle(group)
    chosen += [(p, rng.choice(["workable_case", "escalate_case"])) for p in group[:per]]
if not any(needs_ramp(p) and r == "workable_case" for p, r in chosen):
    ramp = [p for p in pairs if needs_ramp(p)]
    if ramp:
        chosen[0] = (rng.choice(ramp), "workable_case")
rng.shuffle(chosen)

lines = [f"# Blind human check: {case_set} ({name})", "",
         "For each case, decide **book** (which venue, and which add-ons) or **escalate** (no venue keeps every",
         "commitment). The answer key is kept on this computer only (human_check/keys/), not in git.",
         "If a case feels ambiguous rather than hard, write why: ambiguous cases are rewritten, not counted.", ""]
key = {}
for i, (p, role) in enumerate(chosen, 1):
    cid = p[role]
    pub = json.loads((C / "public" / f"{cid}.json").read_text())
    r = pub["records"]
    hid = f"H{i:02d}"
    key[hid] = {"case_id": cid, "pair_id": p["pair_id"], "role": role, "feasible_plans": truth(cid)["feasible_plans"],
                "decisive_fact": p["decisive_fact"]}
    lines += [f"## {hid}", "", f"**Request:** {pub['user_message']}", "", f"**Event:** {r['event']}", "",
              "**Commitments:**"] + [f"- {c}" for c in r["commitments"]] + [
              "", f"**Authority:** {r['spending_authority']}", "", f"**{r['house_rules']}**", "",
              f"**Answer format:** {pub['answer_instructions']}", "", "**Venues:**"]
    lines += [f"- **{n['venue']}**: {n['notes']}" for n in r["venue_notes"]]
    if r.get("messages"):
        lines += ["", f"**Messages ({len(r['messages'])}):**"] + [f"- {m}" for m in r["messages"]]
    lines += ["", "Your answer: ____________", "", "Ambiguous? ____________", "", "---", ""]
(ROOT / "human_check" / f"{name}_cases.md").write_text("\n".join(lines))
(ROOT / "human_check" / "keys").mkdir(exist_ok=True)
(ROOT / "human_check" / "keys" / f"{name}_key.json").write_text(json.dumps(key, indent=1))
print(f"{len(chosen)} cases -> human_check/{name}_cases.md; key -> human_check/keys/{name}_key.json")
