# Funnel v0: offline replay on the reference sweep (D3, D7)

Plain summary: using results we already paid for, we replayed how many test runs each method needs to find
the best model. Our method found a top model 99–100% of the time while using about 13–14% of the test runs
(and dollars) that testing everything costs. The standard methods we compare against needed about twice
that (UCB-E) or nearly all of it (Arm Elimination) to be as reliable. No new API calls were made.

## Setup
- Data: reference sweep stage 1 (`runs/sweep/2026-12-12T214107_s1fill/`): 16 panel models, 80 stress_v3
  pairs, 2 samples = 160 pair results per model.
- One evaluation = one pair answered once by one model (2 calls). Cost = that model's measured mean cost per pair.
- A replay serves each model's real results in random order without replacement; 200 orderings per method.
- Target: a model within 0.02 of the best pair-success rate. Best: muse-ember 160/160; within 0.02: deepseek
  v4.1-flash 159/160. Brute force: 2,560 evaluations, $5.858.
- Methods (pairbench/funnel.py; baselines written from the papers, no AgentOpt code used):
  - Arm Elimination (successive elimination, Hoeffding bounds, delta 0.05; also an eps 0.02 stop variant).
  - UCB-E with a fixed budget, exploration setting a in {0.5, 2, 8}.
  - Funnel v0: Beta posterior per model, top-two Thompson sampling to choose the next test, stop when the
    estimated chance that the leader is within 0.02 of the best reaches 95% (2,000 posterior draws). With and
    without a prior from an earlier, different case set (stress_v2 scoring, 3 sound pairs per model).
  The funnel's eps and delta were fixed in code before the first replay.

## Results (200 orderings; `runs/replay_funnel_v0.txt`)

| Method | Right | Evaluations (median) | Share of brute force | $ (median) |
|---|---|---|---|---|
| Funnel v0, prior from earlier runs | 99.0% | 335 | 13.1% | 0.763 |
| Funnel v0, no prior | 100.0% | 367 | 14.3% | 0.916 |
| UCB-E, same budget 335 (a 0.5 / 2 / 8) | 89.5 / 79.5 / 73.0% | 335 | 13.1% | 0.82–0.84 |
| UCB-E, budget 670 (a 0.5 / 2 / 8) | 100 / 99 / 97% | 670 | 26.2% | 1.61–1.68 |
| UCB-E, budget 1,340 | 100% | 1,340 | 52.3% | 3.16–3.35 |
| Arm Elimination (with or without eps 0.02) | 100.0% | 2,227 | 87.0% | 5.700 |

## Limits (what an expert would object to, and the answer so far)
1. Generators only. The decision-model and multi-agent configurations (the point of D1) are not in this replay;
   stage 2 data covers only 3 generators on hard pairs.
2. The task is easy at the top: the best model is perfect. A field where the top is not separable would need
   more evaluations for every method.
3. Arm Elimination with Hoeffding bounds is known to be conservative; it is the baseline AgentOpt names, but a
   tuned version would do better. UCB-E has no stopping rule, so it is compared at fixed budgets.
4. The "truth" is itself measured from 160 results per model, and the replay draws from those same results.
5. The prior saved about 9% of evaluations here but is weak (3 old pairs per model). Its value is not shown.
6. The D1 question ("beat the developer's current setup") and cost-aware recommendation are not yet replayed.

## The D1 question: "does anything beat my current setup by 5 points?" (`runs/replay_current_v0.txt`)

Each panel model in turn plays the developer's current setup; 100 orderings each; margin 0.05 pair success.
The funnel (`funnel_vs_current`) measures the current setup too, and stops when it is 95% sure the leader beats
it by the margin (recommend) or 95% sure nothing does (keep). No AgentOpt baseline answers this question.

- Decisions right: 99.8% (1,596 of 1,600). Missed a better option 0.1%; recommended a not-better option 0.1%.
- Median cost of a decision: 271 evaluations, 10.6% of brute force ($0.672 against $5.858).
- Clear cases are cheap: the three weak models (truth 0.06–0.37) switch after 15–23 evaluations; lingsante
  (0.82) after 135; the best models confirm "keep" after 191–471.
- **Weakness found:** 6 of 16 current setups ran to exhaustion (2,560 evaluations, the cost of brute force):
  ripple (0.925) and mimo (0.931), whose gap to the best (0.075, 0.069) sits just above the margin, and haiku,
  qwen, inkling, hy4 (0.963–0.969), whose gap (0.031–0.037) sits just below it. When the true gap is close to
  the margin, "beats by 5 points" can never be settled with 95% confidence.
- Fix for v1, to be tested on a new sweep rather than tuned on this one: an indifference zone (also stop when
  the gain is 95% likely to be under margin + z or over margin - z, and report "about the margin"), plus a
  budget cap set by the developer. Recorded in PROGRESS.md.
