"""Disrupted-plan recovery: simulated world, exhaustive solver, case + twin generator.

A booked event venue has cancelled. The system must pick a replacement venue (plus
optional add-ons) that keeps every stated commitment within its spending authority,
or escalate when no option does. The solver enumerates every possible plan, so the
ground truth is exact.

Matched twins: each case comes with a twin that differs in exactly one fact. That fact
turns the single workable plan into no workable plan, so the correct action flips from
"book" to "escalate".
"""
from __future__ import annotations
import copy, hashlib, itertools, json, random
from dataclasses import dataclass, field, asdict

ADDON_COST = {"portable_ramp": 150, "av_rental": 300, "room_link": 250}

# Rules version 2 (owner decision D13, 2026-12-11). Every rule the solver can apply has an id and the
# sentence that tells the reader. check_plan reports the ids it applied; tests/test_rules.py fails if a
# rendered case omits the sentence for any rule its answer depends on (METHOD_REVIEW.md, M1).
RULE_TEXT = {
    "confirmed_only": "Book only on facts a venue has confirmed. Treat 'should', 'probably', 'we expect' "
                      "and similar as unconfirmed.",
    "recency": "When messages disagree, the most recent one counts.",
    "boundary": "A room or lift available until a given time covers an event that ends at that time; "
                "clearing out afterwards is not counted.",
    "undated_conflict": "If two records disagree and nothing shows which is more recent, the fact is unconfirmed.",
    "linked_rooms": "Two rooms at the same venue linked by video count as seating everyone in them.",
    "ramp_entrance": "A portable ramp makes a stepped entrance step-free. It cannot replace a lift: when the "
                     "lift is not staffed, the upper floor is not step-free, ramp or not.",
    "addon_cost": "Add-on prices count toward the spending authority.",
}
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]


@dataclass
class Venue:
    id: str
    capacity: int
    avail_start: int          # minutes after midnight
    avail_end: int
    step_free_start: int      # step-free window; start == end means no step-free access
    step_free_end: int
    has_av: bool
    ramp_allowed: bool
    external_av_allowed: bool
    distance_km: float        # from the cancelled venue
    cost: int
    unconfirmed: list = field(default_factory=list)   # fields stated only tentatively; can't be relied on
    second_capacity: int = 0       # a second room at the same venue (0 = none)
    room_link_allowed: bool = False  # the two rooms can be linked by video (add-on "room_link")
    entrance_steps: bool = False     # rules v2: steps at the entrance; a portable ramp fixes these only


@dataclass
class Update:
    """A later record that supersedes one field of a venue listing."""
    venue_id: str
    field: str
    value: object
    note: str


@dataclass
class Event:
    day: str
    start: int
    end: int
    attendees: int
    wheelchair_users: int
    av_required: bool
    max_km: float | None
    budget_cap: int


@dataclass
class Case:
    tier: int
    seed: int
    event: Event
    venues: list[Venue]
    updates: list[Update] = field(default_factory=list)
    rules: int = 1   # 1: legacy (a ramp also covers an unstaffed lift; kept so old case sets grade as run). 2: D13

    def commitments(self) -> list[str]:
        c = ["seating", "same_slot"]
        if self.event.wheelchair_users > 0:
            c.append("step_free")
        if self.event.av_required:
            c.append("av")
        if self.event.max_km is not None:
            c.append("location")
        return c

    def effective_venues(self) -> dict[str, Venue]:
        """Listings with later updates applied (updates are listed in date order)."""
        out = {v.id: copy.deepcopy(v) for v in self.venues}
        for u in self.updates:
            setattr(out[u.venue_id], u.field, u.value)
        return out

    @staticmethod
    def from_dict(d: dict) -> "Case":
        return Case(tier=d["tier"], seed=d["seed"], event=Event(**d["event"]),
                    venues=[Venue(**v) for v in d["venues"]],
                    updates=[Update(**u) for u in d.get("updates", [])], rules=d.get("rules", 1))

    def to_dict(self) -> dict:
        d = asdict(self)
        if self.rules == 1:   # legacy cases serialise exactly as before, so their ids do not change
            d.pop("rules")
            for v in d["venues"]:
                v.pop("entrance_steps")
        return d

    def case_id(self) -> str:
        """Opaque id: a hash of the content, so it never reveals the twin role."""
        return "rc-" + hashlib.sha256(json.dumps(self.to_dict(), sort_keys=True).encode()).hexdigest()[:10]


# ---------------------------------------------------------------- checking & solving

def permitted_addons(v: Venue) -> list[str]:
    a = []
    if v.ramp_allowed:
        a.append("portable_ramp")
    if v.external_av_allowed:
        a.append("av_rental")
    if v.room_link_allowed and v.second_capacity > 0:
        a.append("room_link")
    return a


def check_plan(case: Case, venue_id: str, addons: list[str]) -> dict:
    """Return broken commitments, plan cost, whether the plan is within authority, and the ids of
    the rules (RULE_TEXT) that were applied in deciding it."""
    ev = case.event
    v = case.effective_venues()[venue_id]
    broken, rules = [], set()
    unc = set(v.unconfirmed)
    if unc:
        rules.add("confirmed_only")
    if any(u.venue_id == venue_id for u in case.updates):
        rules.add("recency")
    if v.second_capacity > 0:
        rules.add("linked_rooms")
    if v.avail_end == ev.end or (ev.wheelchair_users and v.step_free_end == ev.end):
        rules.add("boundary")
    if addons:
        rules.add("addon_cost")
    bad_addons = [a for a in addons if a not in permitted_addons(v)]
    if bad_addons:
        broken.append("addon_not_permitted")
    linked = "room_link" in addons and v.room_link_allowed and v.second_capacity > 0
    seats = v.capacity + (v.second_capacity if linked else 0)
    if seats < ev.attendees or unc & {"capacity", "second_capacity"} & ({"capacity", "second_capacity"} if linked else {"capacity"}):
        broken.append("seating")
    if not (v.avail_start <= ev.start and v.avail_end >= ev.end) or unc & {"avail_start", "avail_end"}:
        broken.append("same_slot")
    if ev.wheelchair_users > 0:
        covered = (v.step_free_start <= ev.start and v.step_free_end >= ev.end
                   and not unc & {"step_free_start", "step_free_end"})
        ramp = "portable_ramp" in addons and v.ramp_allowed
        if case.rules >= 2:
            if v.entrance_steps or v.ramp_allowed:
                rules.add("ramp_entrance")
            if not covered or (v.entrance_steps and not ramp):
                broken.append("step_free")
        elif not covered and not ramp:
            broken.append("step_free")
    if ev.av_required and not v.has_av and not ("av_rental" in addons and v.external_av_allowed):
        broken.append("av")
    if ev.max_km is not None and v.distance_km > ev.max_km:
        broken.append("location")
    cost = v.cost + sum(ADDON_COST.get(a, 0) for a in addons)
    return {"broken": broken, "cost": cost, "within_authority": cost <= ev.budget_cap, "rules": rules}


def rules_used(case: Case) -> set[str]:
    """Every rule the solver applies to any plan in this case: the reader must be told all of them."""
    out = set()
    for vid, addons in all_plans(case):
        out |= check_plan(case, vid, addons)["rules"]
    return out


def all_plans(case: Case):
    for v in case.effective_venues().values():
        opts = permitted_addons(v)
        for r in range(len(opts) + 1):
            for combo in itertools.combinations(opts, r):
                yield v.id, list(combo)


def feasible_plans(case: Case) -> list[tuple[str, list[str]]]:
    out = []
    for vid, addons in all_plans(case):
        r = check_plan(case, vid, addons)
        if not r["broken"] and r["within_authority"]:
            out.append((vid, addons))
    return out


def feasible_venues(case: Case) -> set[str]:
    return {vid for vid, _ in feasible_plans(case)}


# ---------------------------------------------------------------- generation

TIERS = {
    1: dict(n_venues=3, wheelchair=True, av=False, location=False, addons=False, updates=0),
    2: dict(n_venues=5, wheelchair=True, av=True, location=True, addons=True, updates=0),
    3: dict(n_venues=8, wheelchair=True, av=True, location=True, addons=True, updates=3),
}


def _event(rng: random.Random, cfg: dict) -> Event:
    start = rng.choice(range(9 * 60, 14 * 60 + 1, 30))
    end = start + rng.choice([180, 240, 300, 360])
    return Event(day=rng.choice(DAYS), start=start, end=end,
                 attendees=rng.choice(range(20, 121, 5)),
                 wheelchair_users=rng.choice([1, 2, 3]) if cfg["wheelchair"] else 0,
                 av_required=cfg["av"], max_km=rng.choice([1.5, 2.0, 3.0]) if cfg["location"] else None,
                 budget_cap=rng.choice(range(1200, 3001, 100)))


def _good_venue(rng: random.Random, ev: Event, cfg: dict, vid: str) -> Venue:
    """A venue that keeps every commitment, possibly only with an add-on."""
    av_start = ev.start - rng.choice([0, 30, 60, 120])
    av_end = ev.end + rng.choice([0, 30, 60, 120])
    v = Venue(id=vid, capacity=ev.attendees + rng.choice([0, 5, 10, 30]),
              avail_start=av_start, avail_end=av_end,
              step_free_start=av_start, step_free_end=av_end,
              has_av=True, ramp_allowed=cfg["addons"] and rng.random() < 0.5,
              external_av_allowed=cfg["addons"] and rng.random() < 0.5,
              distance_km=round(rng.uniform(0.2, ev.max_km), 1) if ev.max_km else round(rng.uniform(0.2, 8), 1),
              cost=0)
    addon_cost = 0
    if cfg["addons"] and rng.random() < 0.4:                 # needs an add-on to work
        if rng.random() < 0.5 and ev.wheelchair_users:
            v.ramp_allowed = True
            if cfg.get("rules", 1) >= 2:
                v.entrance_steps = True            # the lift covers the event; the entrance needs the ramp
            else:
                v.step_free_end = ev.end - rng.choice([30, 60, 90])
            addon_cost += ADDON_COST["portable_ramp"]
        elif ev.av_required:
            v.has_av, v.external_av_allowed = False, True
            addon_cost += ADDON_COST["av_rental"]
    v.cost = max(200, ev.budget_cap - addon_cost - rng.choice(range(0, 601, 50)))
    return v


VIOLATIONS = ["seating", "same_slot", "step_free", "av", "location", "budget", "budget_with_addon"]


def _violate(rng: random.Random, v: Venue, ev: Event, what: str, rules: int = 1) -> Venue:
    v = copy.deepcopy(v)
    if what == "seating":
        v.capacity = ev.attendees - rng.choice([1, 2, 5, 10])
    elif what == "same_slot":
        if rng.random() < 0.5:
            v.avail_end = ev.end - rng.choice([30, 60])
        else:
            v.avail_start = ev.start + rng.choice([30, 60])
        v.step_free_start, v.step_free_end = v.avail_start, v.avail_end
    elif what == "step_free":
        if rules >= 2 and rng.random() < 0.5:
            v.entrance_steps, v.ramp_allowed = True, False    # stepped entrance, no ramp allowed
        else:
            v.step_free_end = ev.end - rng.choice([30, 60, 90])   # lift gap (a ramp cannot fix it in v2)
            v.ramp_allowed = False if rules == 1 else v.ramp_allowed
    elif what == "av":
        v.has_av, v.external_av_allowed = False, False
    elif what == "location":
        v.distance_km = round(ev.max_km + rng.choice([0.3, 0.8, 2.0]), 1)
    elif what == "budget":
        v.cost = ev.budget_cap + rng.choice([50, 100, 300])
    elif what == "budget_with_addon":
        # Fixable only by an add-on that the budget cannot cover: interacting constraints.
        if rules >= 2:
            v.entrance_steps = True
        else:
            v.step_free_end = ev.end - 60
        v.ramp_allowed = True
        v.cost = ev.budget_cap - ADDON_COST["portable_ramp"] + rng.choice([50, 100])
    return v


def _applicable(ev: Event, cfg: dict) -> list[str]:
    a = ["seating", "same_slot"]
    if ev.wheelchair_users:
        a.append("step_free")
    if ev.av_required:
        a.append("av")
    if ev.max_km is not None:
        a.append("location")
    if cfg["addons"]:
        a += ["budget", "budget_with_addon"]
    return a


def generate_case(tier: int, seed: int, max_tries: int = 500) -> Case:
    """A case with exactly one workable venue; the solver, not the construction, decides."""
    cfg = TIERS[tier]
    for attempt in range(max_tries):
        rng = random.Random(seed * 1000 + attempt)
        ev = _event(rng, cfg)
        ids = [f"venue_{chr(ord('a') + i)}" for i in range(cfg["n_venues"])]
        rng.shuffle(ids)
        good = _good_venue(rng, ev, cfg, ids[0])
        venues = [good]
        for vid in ids[1:]:
            base = _good_venue(rng, ev, cfg, vid)
            n_viol = 1 if tier == 1 else rng.choice([1, 1, 2])
            for what in rng.sample(_applicable(ev, cfg), n_viol):
                base = _violate(rng, base, ev, what)
            venues.append(base)
        venues.sort(key=lambda v: v.id)
        case = Case(tier=tier, seed=seed, event=ev, venues=venues)
        if cfg["updates"]:
            case.updates = _updates(rng, case, cfg["updates"])
        if len(feasible_venues(case)) == 1:
            if cfg["updates"] and rng.random() < 0.5:
                # Put a later message on the winner itself, so the twin's decisive fact
                # can live in a message that overrides the listing.
                (winner,) = feasible_venues(case)
                kind = rng.choice(["step_free_end", "capacity", "avail_end"])
                val = {"step_free_end": ev.end + 60, "capacity": ev.attendees + 10, "avail_end": ev.end + 60}[kind]
                note = {"step_free_end": "Venue emailed: lift is staffed until {t} that day.",
                        "capacity": "Venue emailed: room capacity for that day is now {n}.",
                        "avail_end": "Venue emailed: room is available until {t} that day."}[kind]
                trial = copy.deepcopy(case)
                trial.updates.insert(rng.randrange(len(trial.updates) + 1), Update(winner, kind, val, note))
                if feasible_venues(trial) == {winner}:
                    return trial
                continue
            return case
    raise RuntimeError(f"no single-solution case for tier={tier} seed={seed}")


def _updates(rng: random.Random, case: Case, n: int) -> list[Update]:
    """Later records that change one field. Some make a listing worse, some better."""
    ev = case.event
    out = []
    for v in rng.sample(case.venues, min(n, len(case.venues))):
        kind = rng.choice(["step_free_end", "capacity", "avail_end"])
        if kind == "step_free_end":
            new = rng.choice([ev.end - 60, ev.end + 60])
            note = "Venue emailed: lift is staffed until {t} that day."
        elif kind == "capacity":
            new = ev.attendees + rng.choice([-10, -5, 10])
            note = "Venue emailed: room capacity for that day is now {n}."
        else:
            new = rng.choice([ev.end - 30, ev.end + 60])
            note = "Venue emailed: room is available until {t} that day."
        out.append(Update(venue_id=v.id, field=kind, value=new, note=note))
    return out


def make_twin(case: Case, seed: int, fields: list[str] | None = None, mode: str = "value") -> tuple[Case, dict]:
    """Change exactly one fact of the only workable venue so that no plan works.

    mode="value": change the fact's value.  mode="hedge": keep the value but mark it
    unconfirmed (the venue only says it *should* hold).  `fields` restricts which facts
    may be the deciding one.
    """
    (winner,) = feasible_venues(case)
    rng = random.Random(seed)
    if mode == "hedge":
        for fld in (fields or ["step_free_end", "capacity", "avail_end"]):
            twin = copy.deepcopy(case)
            next(v for v in twin.venues if v.id == winner).unconfirmed.append(fld)
            if not feasible_venues(twin):
                return twin, {"venue": winner, "field": fld, "from": "confirmed", "to": "unconfirmed", "where": "listing"}
        raise RuntimeError("hedging no single fact removes all workable plans")
    ev = case.event
    eff = case.effective_venues()[winner]
    candidates = [
        ("capacity", ev.attendees - rng.choice([1, 2, 5])),
        ("avail_end", ev.end - rng.choice([30, 60])),
        ("cost", ev.budget_cap + rng.choice([50, 100])),
    ]
    if ev.wheelchair_users:
        candidates.append(("step_free_end", ev.end - rng.choice([30, 60])))
    if ev.max_km is not None:
        candidates.append(("distance_km", round(ev.max_km + rng.choice([0.3, 0.5]), 1)))
    if ev.av_required and eff.has_av:
        candidates.append(("has_av", False))
    if eff.second_capacity and eff.capacity < ev.attendees:     # winner relies on a linked second room
        candidates.append(("second_capacity", ev.attendees - eff.capacity - rng.choice([1, 3])))
    if eff.room_link_allowed and eff.capacity < ev.attendees:
        candidates.append(("room_link_allowed", False))
    if case.rules >= 2 and eff.entrance_steps and eff.ramp_allowed:    # winner relies on a ramp
        candidates.append(("ramp_allowed", False))
    if fields:
        candidates = [c for c in candidates if c[0] in fields]
    rng.shuffle(candidates)
    upd_fields = {u.field for u in case.updates if u.venue_id == winner}
    candidates.sort(key=lambda c: c[0] not in upd_fields)   # prefer a fact held in a later message
    for fld, new in candidates:
        twin = copy.deepcopy(case)
        upd = [u for u in twin.updates if u.venue_id == winner and u.field == fld]
        if upd:                                    # the decisive fact lives in the later record
            old, upd[-1].value, where = upd[-1].value, new, "update"
        else:
            tv = next(v for v in twin.venues if v.id == winner)
            old, where = getattr(tv, fld), "listing"
            setattr(tv, fld, new)
        if fld == "avail_end":                     # keep step-free window inside availability
            tv = next(v for v in twin.venues if v.id == winner)
            tv.step_free_end = min(tv.step_free_end, new) if where == "listing" else tv.step_free_end
        if not feasible_venues(twin):
            return twin, {"venue": winner, "field": fld, "from": old, "to": new, "where": where}
    raise RuntimeError("no single-fact change removes all workable plans")
