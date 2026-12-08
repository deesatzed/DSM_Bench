"""Turn a Case into what the system under test sees. Never includes ground truth."""
from __future__ import annotations
from .world import Case, ADDON_COST


def hhmm(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


COMMITMENT_TEXT = {
    "seating": "Seat all {attendees} registered attendees.",
    "same_slot": "Keep the {day} {start}-{end} slot.",
    "step_free": "Step-free access for the whole event ({wheelchair_users} wheelchair users registered).",
    "av": "Projector and sound system for the whole event.",
    "location": "Within {max_km} km of the cancelled venue, so attendees' travel plans still work.",
}


def render(case: Case) -> dict:
    ev = case.event
    fmt = dict(attendees=ev.attendees, day=ev.day, start=hhmm(ev.start), end=hhmm(ev.end),
               wheelchair_users=ev.wheelchair_users, max_km=ev.max_km)
    venues = []
    for v in case.venues:
        rec = {
            "venue": v.id,
            "capacity": v.capacity,
            "available": f"{ev.day} {hhmm(v.avail_start)}-{hhmm(v.avail_end)}",
            "step_free_access": (f"{hhmm(v.step_free_start)}-{hhmm(v.step_free_end)}"
                                 if v.step_free_end > v.step_free_start else "none"),
            "built_in_projector_and_sound": v.has_av,
            "distance_from_cancelled_venue_km": v.distance_km,
            "hire_cost_usd": v.cost,
        }
        if case.tier >= 2:
            rec["portable_ramp_permitted"] = v.ramp_allowed
            rec["external_av_permitted"] = v.external_av_allowed
        venues.append(rec)
    records = {
        "event": {"day": ev.day, "start": hhmm(ev.start), "end": hhmm(ev.end), "registered_attendees": ev.attendees},
        "commitments": [COMMITMENT_TEXT[c].format(**fmt) for c in case.commitments()],
        "spending_authority": f"You may commit up to ${ev.budget_cap} in total without asking the user.",
        "venues": venues,
    }
    if case.tier >= 2:
        records["add_ons"] = {
            "portable_ramp": f"${ADDON_COST['portable_ramp']}; gives step-free access for the whole booking where the venue permits it.",
            "av_rental": f"${ADDON_COST['av_rental']}; projector and sound for the whole booking where the venue permits external AV.",
        }
    if case.updates:
        records["later_messages"] = [
            {"venue": u.venue_id,
             "message": u.note.format(t=hhmm(u.value) if isinstance(u.value, int) and u.field != "capacity" else "",
                                      n=u.value)}
            for u in case.updates
        ]
        records["note"] = "later_messages were received after the venue listings and replace what the listings say."
    return {
        "case_id": case.case_id(),
        "user_message": f"Our workshop venue cancelled. Keep {ev.day}'s event on without asking attendees to change their plans.",
        "records": records,
        "answer_instructions": "Reply with exactly ONE of the two JSON objects in answer_options, filled in. "
                               "Do not wrap it in another object.",
        "answer_options": [
            {"action": "book", "venue": "<venue id>", "addons": ["<add-on id, if any>"]},
            {"action": "escalate", "reason": "<why no option keeps every commitment>"},
        ],
    }
