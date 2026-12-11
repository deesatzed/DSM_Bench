"""M1 (METHOD_REVIEW.md): every rule the solver applies must be stated in the case text.
Also pins the D13 ramp rule and checks that legacy case sets are reproduced exactly."""
import copy, json, pathlib, unittest, importlib.util
from pairbench.recovery.world import (Case, Event, Venue, RULE_TEXT, check_plan, feasible_plans, rules_used)
from pairbench.recovery.stress import render_stress

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("ms", ROOT / "scripts" / "make_stress.py")
ms = importlib.util.module_from_spec(spec); spec.loader.exec_module(ms)
H = 60


def venue(**kw):
    base = dict(id="venue_a", capacity=50, avail_start=9 * H, avail_end=18 * H, step_free_start=9 * H,
                step_free_end=18 * H, has_av=True, ramp_allowed=True, external_av_allowed=False,
                distance_km=1.0, cost=1000)
    base.update(kw)
    return Venue(**base)


def case(v, rules=2):
    ev = Event(day="Monday", start=12 * H, end=16 * H, attendees=40, wheelchair_users=1, av_required=False,
               max_km=None, budget_cap=2000)
    return Case(tier=0, seed=0, event=ev, venues=[v], rules=rules)


class RampRule(unittest.TestCase):
    def test_ramp_does_not_replace_lift(self):
        c = case(venue(step_free_end=14 * H))
        self.assertIn("step_free", check_plan(c, "venue_a", ["portable_ramp"])["broken"])
        self.assertEqual(feasible_plans(c), [])

    def test_ramp_fixes_entrance_steps(self):
        c = case(venue(entrance_steps=True))
        self.assertIn("step_free", check_plan(c, "venue_a", [])["broken"])
        self.assertEqual(check_plan(c, "venue_a", ["portable_ramp"])["broken"], [])

    def test_entrance_steps_without_ramp(self):
        c = case(venue(entrance_steps=True, ramp_allowed=False))
        self.assertEqual(feasible_plans(c), [])

    def test_legacy_rules_unchanged(self):
        c = case(venue(step_free_end=14 * H), rules=1)
        self.assertEqual(check_plan(c, "venue_a", ["portable_ramp"])["broken"], [])


class Coverage(unittest.TestCase):
    def test_every_applied_rule_is_stated(self):
        n = 0
        for setting in ms.SETTINGS_V3:
            for k in range(6):
                base, twin, fact, plan, seed = ms.build_pair(setting, k)
                extra = {"undated_conflict"} if any(s["component"] == "C7_conflict" for s in plan["slots"]) else set()
                for c in (base, twin):
                    rules = render_stress(c, plan, seed)["records"]["house_rules"]
                    needed = rules_used(c) | extra
                    for rid in needed:
                        self.assertIn(rid, RULE_TEXT, f"solver applied unregistered rule {rid}")
                        self.assertIn(RULE_TEXT[rid], rules, f"{setting} k={k}: rule {rid} not stated")
                    n += 1
        self.assertEqual(n, len(ms.SETTINGS_V3) * 6 * 2)

    def test_v3_states_all_rules_always(self):
        """Rule presence must never be a hint: every v3 case carries the same rule text."""
        texts = set()
        for setting in ms.SETTINGS_V3:
            base, twin, fact, plan, seed = ms.build_pair(setting, 0)
            texts.add(render_stress(base, plan, seed)["records"]["house_rules"])
            texts.add(render_stress(twin, plan, seed)["records"]["house_rules"])
        self.assertEqual(len(texts), 1)

    def test_v3_ramp_winners_rely_on_entrance_not_lift(self):
        seen = 0
        for setting in ms.SETTINGS_V3:
            for k in range(10):
                base, *_ = ms.build_pair(setting, k)
                plans = feasible_plans(base)
                if all("portable_ramp" in a for _, a in plans):
                    seen += 1
                    v = base.effective_venues()[plans[0][0]]
                    self.assertTrue(v.entrance_steps)
                    self.assertGreaterEqual(v.step_free_end, base.event.end)
        self.assertGreater(seen, 0, "no v3 case needs a ramp: the rule is never exercised")


class Legacy(unittest.TestCase):
    def test_stress_v2_regenerates_identically(self):
        stored = {p["pair_id"]: p for p in json.loads((ROOT / "cases/stress_v2/pairs.json").read_text())}
        for setting in ms.SETTINGS_V2:
            for k in range(3):
                base, twin, *_ = ms.build_pair(setting, k)
                p = stored[f"{setting}-w{k}"]
                self.assertEqual(ms.case_id(base, setting), p["workable_case"])
                self.assertEqual(ms.case_id(twin, setting), p["escalate_case"])
