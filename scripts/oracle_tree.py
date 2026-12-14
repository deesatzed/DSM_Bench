"""Free oracle check for the learned-tree idea (DESIGN_TREES.md, "Learned tree").

Unit: one venue in one case. Label: does the venue appear in the case's feasible plans (truth)?
Features come from the TRUE values (no model calls), in two sets:
  raw       the venue's listed numbers and flags plus the event's requirements (the tree must learn
            comparisons like capacity >= attendees itself, which a single-feature split cannot do)
  questions yes/no answers to per-requirement reading questions a decision model could be asked
            ("does it seat everyone?", "is the lift on for the whole slot?"), plus cost headroom
            computed by code
Train on stress_v3, test on stress_v3b + stress_v3c (different worlds, so twins never straddle).
Reports venue accuracy, whole-case accuracy (every venue in the case right) and mean path length
(= questions asked per venue) for each depth limit.
Usage: python scripts/oracle_tree.py
"""
from __future__ import annotations
import json, sys
from pathlib import Path
import numpy as np
from sklearn.tree import DecisionTreeClassifier, export_text

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pairbench.recovery.world import Case  # noqa: E402

RAW = ["capacity", "second_capacity", "avail_start", "avail_end", "step_free_start", "step_free_end",
       "has_av", "ramp_allowed", "external_av_allowed", "room_link_allowed", "entrance_steps",
       "distance_km", "cost", "n_unconfirmed",
       "ev_start", "ev_end", "ev_attendees", "ev_wheelchair", "ev_av_required", "ev_max_km",
       "ev_budget_cap", "rules"]


def rows(set_name: str):
    out = []
    for f in sorted((ROOT / "cases" / set_name / "truth").glob("*.json")):
        d = json.loads(f.read_text())
        case = Case.from_dict(d["case"])
        ev = case.event
        ok = {v for v, _ in d["feasible_plans"]}
        for vid, v in case.effective_venues().items():
            unc = set(v.unconfirmed)
            raw = [v.capacity, v.second_capacity, v.avail_start, v.avail_end, v.step_free_start,
                   v.step_free_end, v.has_av, v.ramp_allowed, v.external_av_allowed, v.room_link_allowed,
                   v.entrance_steps, v.distance_km, v.cost, len(unc),
                   ev.start, ev.end, ev.attendees, ev.wheelchair_users > 0, ev.av_required,
                   ev.max_km if ev.max_km is not None else 99, ev.budget_cap, case.rules]
            q = {
                "seats_all_confirmed": v.capacity >= ev.attendees and "capacity" not in unc,
                "seats_all_with_link": (v.capacity + v.second_capacity >= ev.attendees and v.room_link_allowed
                                        and v.second_capacity > 0 and not unc & {"capacity", "second_capacity"}),
                "room_whole_slot": (v.avail_start <= ev.start and v.avail_end >= ev.end
                                    and not unc & {"avail_start", "avail_end"}),
                "lift_whole_slot": (v.step_free_start <= ev.start and v.step_free_end >= ev.end
                                    and not unc & {"step_free_start", "step_free_end"}),
                "entrance_steps": v.entrance_steps,
                "ramp_allowed": v.ramp_allowed,
                "has_av": v.has_av,
                "external_av_allowed": v.external_av_allowed,
                "within_distance": ev.max_km is None or v.distance_km <= ev.max_km,
                "needs_step_free": ev.wheelchair_users > 0,
                "needs_av": ev.av_required,
                "rules_v2": case.rules >= 2,
                "cost_headroom": ev.budget_cap - v.cost,          # code arithmetic, not a model answer
            }
            out.append({"case": f.stem, "raw": raw, "q": q, "y": vid in ok})
    return out


def table(rs, kind):
    if kind == "raw":
        return np.array([r["raw"] for r in rs], float), RAW
    names = list(rs[0]["q"])
    return np.array([[float(r["q"][n]) for n in names] for r in rs]), names


def case_acc(rs, pred):
    by = {}
    for r, p in zip(rs, pred):
        by.setdefault(r["case"], []).append(p == r["y"])
    return np.mean([all(v) for v in by.values()]), len(by)


def main():
    train = rows("stress_v3")
    test = rows("stress_v3b") + rows("stress_v3c")
    ytr = np.array([r["y"] for r in train]); yte = np.array([r["y"] for r in test])
    print(f"train: {len(train)} venues in {len({r['case'] for r in train})} cases, {ytr.mean():.1%} workable")
    print(f"test:  {len(test)} venues in {len({r['case'] for r in test})} cases, {yte.mean():.1%} workable")
    print(f"always-'no' baseline: venue acc {1 - yte.mean():.1%}, "
          f"case acc {case_acc(test, [False] * len(test))[0]:.1%}\n")
    for kind in ("raw", "questions"):
        Xtr, names = table(train, kind); Xte, _ = table(test, kind)
        print(f"== features: {kind} ({len(names)})")
        print("depth  leaves  venue_acc  case_acc  mean_path(questions/venue)")
        best = None
        for depth in [1, 2, 3, 4, 5, 6, 8, 10, None]:
            t = DecisionTreeClassifier(max_depth=depth, random_state=0).fit(Xtr, ytr)
            p = t.predict(Xte)
            va = (p == yte).mean(); ca, _ = case_acc(test, p)
            path = t.decision_path(Xte).sum(axis=1).mean() - 1   # nodes visited minus the leaf
            print(f"{str(depth):>5}  {t.get_n_leaves():>6}  {va:>9.1%}  {ca:>8.1%}  {path:>6.2f}")
            if best is None or va > best[0] + 1e-9:
                best = (va, depth, t)
        print(f"\nsmallest depth with the best venue accuracy: {best[1]}")
        if kind == "questions":
            print(export_text(best[2], feature_names=names, decimals=0))
        print()


if __name__ == "__main__":
    main()
