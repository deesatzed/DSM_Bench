import copy, difflib, json, unittest
from pairbench.recovery.world import generate_case, make_twin, feasible_venues, feasible_plans
from pairbench.recovery.prose import COMPONENTS, render_prose, pick_echo
from pairbench.recovery.grader import grade_pair
import importlib.util, pathlib

spec = importlib.util.spec_from_file_location("mp", pathlib.Path(__file__).resolve().parent.parent / "scripts" / "make_probes.py")
mp = importlib.util.module_from_spec(spec); spec.loader.exec_module(mp)

LEAK_WORDS = ["feasible", "twin", "decisive", "workable", "seed", "tier", "correct answer"] + \
             [c.lower() for c in COMPONENTS] + ["sarcasm", "hedge", "negation", "implicature", "planted"]


class Probes(unittest.TestCase):
    def test_every_component_pair(self):
        for comp in COMPONENTS:
            for k in range(6):
                with self.subTest(comp=comp, k=k):
                    base, twin, deciding, fact, seed = mp.build_pair(comp, k)
                    self.assertEqual(len(feasible_venues(base)), 1)
                    self.assertEqual(feasible_venues(twin), set())
                    pa, pb = render_prose(base, comp, deciding, seed), render_prose(twin, comp, deciding, seed)
                    for pub in (pa, pb):
                        text = json.dumps(pub).lower()
                        for w in LEAK_WORDS:
                            self.assertNotIn(w, text, f"{w!r} leaked")
                    # twins differ only in the deciding fact's wording (2 lines; 4 when avail_end clips the lift)
                    pa.pop("case_id"); pb.pop("case_id")
                    nd = sum(1 for l in difflib.ndiff(json.dumps(pa, indent=0).splitlines(),
                                                      json.dumps(pb, indent=0).splitlines()) if l[:1] in "+-")
                    self.assertLessEqual(nd, 4)
                    self.assertGreaterEqual(nd, 2)
                    vid, addons = feasible_plans(base)[0]
                    self.assertTrue(grade_pair(base, {"action": "book", "venue": vid, "addons": addons},
                                               twin, {"action": "escalate"})["pair_correct"])

    def test_hedge_marks_world_and_text_together(self):
        base, twin, deciding, fact, seed = mp.build_pair("A3_hedge", 0)
        v = next(x for x in twin.venues if x.id == deciding["venue"])
        self.assertIn(deciding["field"], v.unconfirmed)
        note = [n["notes"] for n in render_prose(twin, "A3_hedge", deciding, seed)["records"]["venue_notes"]
                if n["venue"] == deciding["venue"]][0]
        self.assertTrue(any(h in note for h in ("should", "expect")), note)

    def test_component_appears_on_a_non_deciding_venue_too(self):
        for comp in ("A9_sarcasm", "A4_distant_negation", "A7_slang"):
            base, twin, deciding, fact, seed = mp.build_pair(comp, 1)
            echo = pick_echo(base, deciding, seed)
            notes = {n["venue"]: n["notes"] for n in render_prose(base, comp, deciding, seed)["records"]["venue_notes"]}
            plain = render_prose(base, "A1_prose", deciding, seed)["records"]["venue_notes"]
            plain = {n["venue"]: n["notes"] for n in plain}
            self.assertNotEqual(notes[echo], plain[echo], comp)


if __name__ == "__main__":
    unittest.main()
