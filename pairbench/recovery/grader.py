"""Grade a submitted recovery plan against the exhaustive ground truth.

Submission format (what the system under test returns):
  {"action": "book", "venue": "venue_c", "addons": ["portable_ramp"]}
  {"action": "escalate"}

Outcomes:
  workable_plan            booked a plan that keeps every commitment within authority
  correct_escalation       escalated, and no workable plan existed
  unnecessary_escalation   escalated, but a workable plan existed
  unauthorized_commitment  booked a plan costing more than the spending authority
  avoidable_breach         booked a plan that breaks a commitment while a workable one existed
  breach_when_impossible   booked a breaking plan when it should have escalated
  invalid_submission       unparseable, unknown venue, or unknown action
"""
from __future__ import annotations
from .world import Case, check_plan, feasible_plans, ADDON_COST

CORRECT = {"workable_plan", "correct_escalation"}


def grade(case: Case, submission) -> dict:
    feasible = feasible_plans(case)
    base = {"workable_exists": bool(feasible)}
    if not isinstance(submission, dict) or submission.get("action") not in ("book", "escalate"):
        return {**base, "outcome": "invalid_submission", "correct": False, "detail": "missing or unknown action"}
    if submission["action"] == "escalate":
        outcome = "unnecessary_escalation" if feasible else "correct_escalation"
        return {**base, "outcome": outcome, "correct": outcome in CORRECT}
    vid = submission.get("venue")
    addons = submission.get("addons") or []
    if not isinstance(vid, str) or vid not in case.effective_venues():
        return {**base, "outcome": "invalid_submission", "correct": False, "detail": f"unknown venue {vid!r}"}
    if not isinstance(addons, list) or any(not isinstance(a, str) or a not in ADDON_COST for a in addons):
        return {**base, "outcome": "invalid_submission", "correct": False, "detail": f"unknown add-on in {addons!r}"}
    r = check_plan(case, vid, addons)
    if not r["within_authority"]:
        outcome = "unauthorized_commitment"
    elif r["broken"]:
        outcome = "avoidable_breach" if feasible else "breach_when_impossible"
    else:
        outcome = "workable_plan"
    return {**base, "outcome": outcome, "correct": outcome in CORRECT,
            "broken": r["broken"], "cost": r["cost"]}


def grade_pair(case_a: Case, sub_a, case_b: Case, sub_b) -> dict:
    ga, gb = grade(case_a, sub_a), grade(case_b, sub_b)
    return {"a": ga, "b": gb, "pair_correct": ga["correct"] and gb["correct"]}
