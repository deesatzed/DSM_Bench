import copy, difflib, json, unittest, importlib.util, pathlib
from pairbench.recovery.world import feasible_venues, feasible_plans, check_plan
from pairbench.recovery.grader import grade_pair
from pairbench.recovery.stress import render_stress, generate_stress, dur_words, POOL, REASONING

spec = importlib.util.spec_from_file_location("ms", pathlib.Path(__file__).resolve().parent.parent / "scripts" / "make_stress.py")
ms = importlib.util.module_from_spec(spec); spec.loader.exec_module(ms)

LEAK_WORDS = ["feasible", "twin", "decisive", "workable", "seed", "tier", "correct answer", "near miss",
              "distractor", "stacked", "sarcasm", "hedge", "negation", "implicature", "planted", "multihop"] + \
             [c.lower() for c in POOL + REASONING]


def comparable(pub):
    """Public case with the id removed and messages sorted, for twin-vs-twin diffs."""
    pub = copy.deepcopy(pub)
    pub.pop("case_id")
    if "messages" in pub["records"]:
        pub["records"]["messages"] = sorted(pub["records"]["messages"])
    pub["records"]["venue_notes"] = sorted(pub["records"]["venue_notes"], key=lambda n: n["venue"])
    return [l.rstrip(",") for l in json.dumps(pub, indent=0).splitlines()]


class Stress(unittest.TestCase):
    def test_every_setting_pair(self):
        for setting in ms.ALL:
            for k in range(3):
                with self.subTest(setting=setting, k=k):
                    base, twin, fact, plan, seed = ms.build_pair(setting, k)
                    self.assertEqual(len(feasible_venues(base)), 1)
                    self.assertEqual(feasible_venues(twin), set())
                    pa, pb = render_stress(base, plan, seed), render_stress(twin, plan, seed)
                    for pub in (pa, pb):
                        text = json.dumps(pub).lower()
                        for w in LEAK_WORDS:
                            self.assertNotIn(w, text, f"{w!r} leaked")
                    nd = sum(1 for l in difflib.ndiff(comparable(pa), comparable(pb)) if l[:1] in "+-")
                    limit = 1 if plan["slots"][0]["component"] == "C7_conflict" else 4
                    self.assertGreaterEqual(nd, 1)
                    self.assertLessEqual(nd, limit, f"{nd} lines differ")
                    vid, addons = feasible_plans(base)[0]
                    self.assertTrue(grade_pair(base, {"action": "book", "venue": vid, "addons": addons},
                                               twin, {"action": "escalate"})["pair_correct"])

    def test_same_worlds_across_comparable_settings(self):
        a = ms.build_pair("S0_base", 2)[0].to_dict()
        b = ms.build_pair("D60_distractors", 2)[0].to_dict()
        self.assertEqual(a, b)

    def test_near_misses_fail_exactly_one_check(self):
        case = generate_stress(4, 7, 5)
        (winner,) = feasible_venues(case)
        for vid in case.effective_venues():
            if vid == winner:
                continue
            r = check_plan(case, vid, [])
            causes = set(r["broken"]) | ({"budget"} if not r["within_authority"] else set())
            if "same_slot" in causes:          # the lift is only staffed while the room is open
                causes.discard("step_free")
            self.assertEqual(len(causes), 1, (vid, causes))

    def test_conflict_rendered_exactly_where_world_marks_unconfirmed(self):
        base, twin, fact, plan, seed = ms.build_pair("R_C7_conflict", 0)
        for case in (base, twin):
            msgs = render_stress(case, plan, seed)["records"].get("messages", [])
            marked = {v.id for v in case.venues if v.unconfirmed}
            said = {m.split("Forwarded by ")[1].split("'s")[0] for m in msgs if m.startswith("Forwarded by")}
            self.assertEqual(marked, said)

    def test_price_arithmetic_adds_up(self):
        base, twin, fact, plan, seed = ms.build_pair("R_C1_price_arith", 0)
        for case in (base, twin):
            pub = render_stress(case, plan, seed)
            for n in pub["records"]["venue_notes"]:
                v = case.effective_venues()[n["venue"]]
                if "room fee" in n["notes"]:
                    nums = [int(x) for x in __import__("re").findall(r"\$(\d+)", n["notes"])]
                    room, per_head, cleaning = nums
                    self.assertEqual(room + per_head * case.event.attendees + cleaning, v.cost)
                elif "deposit" in n["notes"]:
                    d, bal = [int(x) for x in __import__("re").findall(r"\$(\d+)", n["notes"])]
                    self.assertEqual(d + bal, v.cost)

    def test_duration_words(self):
        self.assertEqual(dur_words(330), "five and a half hours")
        self.assertEqual(dur_words(60), "one hour")


if __name__ == "__main__":
    unittest.main()


class Structural(unittest.TestCase):
    def test_linked_room_rules(self):
        from pairbench.recovery.world import Case, Event, Venue
        ev = Event("Monday", 600, 840, 50, 0, False, None, 2000)
        v = Venue("venue_a", 40, 540, 900, 540, 900, True, False, False, 1.0, 1700,
                  second_capacity=10, room_link_allowed=True)
        c = Case(0, 0, ev, [v])
        self.assertIn("seating", check_plan(c, "venue_a", [])["broken"])
        self.assertEqual(check_plan(c, "venue_a", ["room_link"])["broken"], [])
        self.assertTrue(check_plan(c, "venue_a", ["room_link"])["within_authority"])    # 1700 + 250 = 1950 <= 2000
        v.cost = 1800
        self.assertFalse(check_plan(c, "venue_a", ["room_link"])["within_authority"])   # 1800 + 250 = 2050 > 2000
        v.room_link_allowed = False
        self.assertIn("addon_not_permitted", check_plan(c, "venue_a", ["room_link"])["broken"])

    def test_some_v2_winners_need_an_addon(self):
        need = 0
        for setting in ms.SETTINGS_V2:
            for k in range(5):
                base = ms.build_pair(setting, k)[0]
                need += bool(feasible_plans(base)[0][1])
        self.assertGreater(need, 3)
