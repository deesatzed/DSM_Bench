import random, unittest, importlib.util, pathlib, collections
from pairbench.roles import quiz_items, score, check_truth
from pairbench.recovery.world import feasible_venues

spec = importlib.util.spec_from_file_location("ms", pathlib.Path(__file__).resolve().parent.parent / "scripts" / "make_stress.py")
ms = importlib.util.module_from_spec(spec); spec.loader.exec_module(ms)


class Roles(unittest.TestCase):
    def test_winner_keeps_everything_and_twin_does_not(self):
        for setting in ("S0_base", "J5_joint", "R_C7_conflict", "R_C1_price_arith"):
            base, twin, fact, plan, seed = ms.build_pair(setting, 0)
            (w,) = feasible_venues(base)
            self.assertTrue(all(check_truth(base, w).values()), setting)
            self.assertFalse(all(check_truth(twin, w).values()), setting)

    def test_items_are_well_formed_and_balanced(self):
        truths = collections.Counter()
        for setting in ms.SETTINGS:
            base, twin, fact, plan, seed = ms.build_pair(setting, 1)
            for case in (base, twin):
                for it in quiz_items(case, plan, random.Random(0)):
                    q = it["question"]
                    if q["type"] == "choice":
                        self.assertIn(it["truth"], q["criteria"])
                    truths[(it["role"], it["truth"])] += 1
        # both answers occur for every role, so a model can't score well by always saying one thing
        self.assertTrue(truths[("R1", True)] and truths[("R1", False)])
        self.assertTrue(truths[("R2", "enough")] and truths[("R2", "not_enough")] and truths[("R2", "not_confirmed")])
        self.assertTrue(truths[("R3", "none")] and sum(v for (r, t), v in truths.items() if r == "R3" and t != "none"))

    def test_scoring(self):
        item = {"truth": True, "question": {"type": "noul"}}
        self.assertAlmostEqual(score(item, {"type": "noul", "noul": 0.9})["brier"], 0.01)
        item = {"truth": "b", "question": {"type": "choice", "criteria": {"a": "", "b": ""}}}
        s = score(item, {"type": "choice", "probabilities": {"a": 0.25, "b": 0.75}})
        self.assertTrue(s["top_right"]); self.assertAlmostEqual(s["brier"], 0.125)
        self.assertFalse(score(item, {"type": "refusal"})["answered"])


if __name__ == "__main__":
    unittest.main()
