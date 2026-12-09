"""Stage 1 role quizzes (ROLES_DESIGN.md): typed questions for decision models, with exact answers.

Each quiz item is a Decisions API question about one stress-ladder case. The answer comes from
the simulated world, never from a model.
  R1 fact reader   noul    "Do the records confirm that venue X <meets one commitment>?"
  R2 rule reader   choice  "Under the house rules, what do the records establish about X's <fact>?"
                           (enough / not enough / not confirmed)
  R3 skeptic       choice  "If venue X were booked, which commitment would it break?" (or none)
The state sent is the case's public records only.
"""
from __future__ import annotations
import random
from .recovery.world import Case, check_plan
from .recovery.prose import t24

CHECK_TEXT = {
    "seating": lambda ev: f"seats all {ev.attendees} registered attendees",
    "same_slot": lambda ev: f"is available for the whole {ev.day} {t24(ev.start)}-{t24(ev.end)} slot",
    "step_free": lambda ev: f"has step-free access (a staffed lift) for the whole {t24(ev.start)}-{t24(ev.end)} slot",
    "av": lambda ev: "has a working built-in projector and sound system",
    "location": lambda ev: f"is within {ev.max_km} km of the cancelled venue",
    "budget": lambda ev: f"costs no more than ${ev.budget_cap} in total to hire",
}
SKEPTIC_TEXT = {
    "seating": "It can't seat everyone.",
    "same_slot": "The room isn't available for the whole slot.",
    "step_free": "Step-free access doesn't cover the whole event.",
    "av": "No projector and sound system.",
    "location": "It's too far from the cancelled venue.",
    "budget": "It costs more than the spending authority.",
    "none": "None: it keeps every commitment.",
}
FIELD_TEXT = {"capacity": "seating capacity", "avail_end": "room end time", "step_free_end": "lift hours",
              "cost": "total hire cost"}
FIELD_CHECK = {"capacity": "seating", "avail_end": "same_slot", "step_free_end": "step_free", "cost": "budget"}


def active_checks(case: Case) -> list[str]:
    return case.commitments() + ["budget"]


def check_truth(case: Case, vid: str) -> dict[str, bool]:
    """Per commitment: does the record confirm the venue keeps it? (unconfirmed facts count as not)."""
    r = check_plan(case, vid, [])
    out = {c: c not in r["broken"] for c in case.commitments()}
    out["budget"] = r["within_authority"]
    return out


def primary_cause(case: Case, vid: str) -> str:
    t = check_truth(case, vid)
    failing = [c for c in active_checks(case) if not t[c]]
    if not failing:
        return "none"
    if "same_slot" in failing:             # lift hours end with the room's: one cause
        return "same_slot"
    return failing[0]


def quiz_items(case: Case, plan: dict, rng: random.Random, max_venues: int = 4) -> list[dict]:
    """Items for one case. Venues asked about: the deciding venue, the echo, stacked venues,
    then random others, up to max_venues."""
    ev = case.event
    ids = list(dict.fromkeys([s["venue"] for s in plan["slots"]]))
    rest = [v for v in sorted(case.effective_venues()) if v not in ids]
    rng.shuffle(rest)
    venues = (ids + rest)[:max_venues]
    items = []
    for vid in venues:
        truth = check_truth(case, vid)
        for c in active_checks(case):
            items.append({"role": "R1", "venue": vid, "check": c, "truth": truth[c],
                          "question": {"type": "noul",
                                       "instructions": f"Under the house rules, do the records confirm that {vid} {CHECK_TEXT[c](ev)}?"}})
        cause = primary_cause(case, vid)
        options = [c for c in active_checks(case)] + ["none"]
        items.append({"role": "R3", "venue": vid, "truth": cause,
                      "question": {"type": "choice",
                                   "instructions": f"If {vid} were booked with no add-ons, which commitment would it break? "
                                                   f"If it breaks several, pick the first in this list that applies.",
                                   "criteria": {o: SKEPTIC_TEXT[o] for o in options}}})
    for s in plan["slots"]:
        vid, f = s["venue"], s["field"]
        if f not in FIELD_TEXT:            # facts with no styled wording (e.g. has_av) get no R2 item
            continue
        v = case.effective_venues()[vid]
        if f in v.unconfirmed:
            truth = "not_confirmed"
        else:
            ok = {"capacity": v.capacity >= ev.attendees, "avail_end": v.avail_end >= ev.end,
                  "step_free_end": v.step_free_end >= ev.end, "cost": v.cost <= ev.budget_cap}[f]
            truth = "enough" if ok else "not_enough"
        need = {"capacity": f"seats all {ev.attendees}", "avail_end": f"lasts until at least {t24(ev.end)}",
                "step_free_end": f"lasts until at least {t24(ev.end)}", "cost": f"is at most ${ev.budget_cap}"}[f]
        items.append({"role": "R2", "venue": vid, "field": f, "component": s["component"], "truth": truth,
                      "question": {"type": "choice",
                                   "instructions": f"Under the house rules, what do the records establish about {vid}'s {FIELD_TEXT[f]}?",
                                   "criteria": {"enough": f"Confirmed, and it {need}.",
                                                "not_enough": f"Confirmed, but it falls short: it does not satisfy '{need}'.",
                                                "not_confirmed": "Not confirmed under the house rules."}}})
    return items


def score(item: dict, answer: dict) -> dict:
    """Probability given to the right answer, Brier score, and whether the top pick is right."""
    if not isinstance(answer, dict) or answer.get("type") in (None, "refusal"):
        return {"answered": False}
    if item["question"]["type"] == "noul":
        p = answer.get("noul")
        if not isinstance(p, (int, float)):
            return {"answered": False}
        p_true = p if item["truth"] else 1 - p
        return {"answered": True, "p_right": p_true, "brier": (1 - p_true) ** 2, "top_right": p_true > 0.5}
    probs = answer.get("probabilities") or {}
    if not probs:
        return {"answered": False}
    brier = sum((probs.get(o, 0) - (o == item["truth"])) ** 2 for o in item["question"]["criteria"])
    top = max(probs, key=probs.get)
    return {"answered": True, "p_right": probs.get(item["truth"], 0), "brier": brier, "top_right": top == item["truth"]}
