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

## Funnel v1 (D22): indifference zone and budget cap (`runs/replay_v1.txt`)

Same sweep as v0 (no other sweep exists), so not a held-out test. Parameters fixed in D22 before running:
margin 0.05, zone 0.02, 95%, budget 640 evaluations (25% of brute force). 100 orderings per current setup.

- Right 97.4%, wrong 1.2%, undecided at budget 1.4%. Median 167 evaluations (6.5% of brute force, $0.430);
  the worst case is now the cap (640), where v0 ran 6 of 16 setups to 2,560.
- Wrong answers are 4–5% for setups just above the margin (nemotron, minimax, luna, ripple): a switch to a model
  that is better, but by less than 0.03. That matches the 95% confidence setting; lowering it to 1% would cost
  more evaluations.
- Undecided: qwen 11%, mimo 6%, others 0–3% (gaps 0.031–0.069, inside or at the edge of the zone).

## How many answers to combine (D22, `runs/voting_v0.txt`)

Pre-registered predictor (beta-binomial across pairs, from 2 answers per pair) against measured majority-of-3:

| Generator, items | Solo (mean of 2) | Predicted vote3 | Measured vote3 |
|---|---|---|---|
| gpt-6-luna, v3 Y3+Y4 (40) | 0.850 | 0.872 | 0.950 |
| minimax-m3.1-flash, v3 Y3+Y4 (40) | 0.787 | 0.843 | 0.875 |
| lingsante-3.1-air-vl, v3 Y3+Y4 (40) | 0.662 | 0.675 | 0.775 |
| gpt-6-luna, v3b new hard (80) | 0.825 | 0.872 | 0.925 |

- The predictor gets the direction right (voting helps all four) but is low every time, by 3–10 points.
- Exploratory, not pre-registered (`runs/voting_case_level_exploratory.txt`): predicting per case instead of
  per pair closes part of the gap (0.907, 0.850, 0.683, 0.859), still 2.5–9 points low.
- Likely remaining cause: the model treats every wrong answer as the same wrong answer. Real wrong answers
  often differ (different venues), and when all three answers differ the first one is used, so a right first
  answer survives. A predictor that uses how often wrong answers agree is the next candidate, to be tested on
  data it was not built on.
- Practical reading for the recommender: from 2 answers per pair it can already say which models gain from
  voting (those whose 2 answers split on many pairs: ripple, mimo, minimax, nemotron, luna) and which cannot
  (the top models split on 0–4 of 80 pairs), but it understates the size of the gain.

## D25: held-out test on public data (salvage Phase 1, `runs/replay_d25.txt`) — NOT FEASIBLE as designed

Pass rules fixed before running (DECISIONS.md D25): right >= 95%, wrong <= 3%, undecided <= 10%, median
evaluations <= 25% of brute force; feasible if a version passes on our sweep and on 2 of 3 HELM datasets.

| Data | Options | v1 right / wrong / undecided, median evals | v2 (paired) |
|---|---|---|---|
| Our sweep (development) | 16 | 96.7 / 1.2 / 2.1%, 7.1% — PASS | 53.9 / 0.4 / 45.8%, 20.0% — fail |
| HELM GPQA | 70 | 78.7 / 20.0 / 1.3%, 0.3% — fail | 88.0 / 6.0 / 6.0%, 0.7% — fail |
| HELM MMLU-Pro | 70 | 87.7 / 12.0 / 0.3%, 0.3% — fail | 87.3 / 5.5 / 7.2%, 0.5% — fail |
| HELM Omni-MATH | 70 | 81.2 / 17.8 / 1.0%, 0.1% — fail | 96.8 / 2.0 / 1.2%, 0.3% — PASS |

Our D21, D23 and D24 data have 3-4 options and 40-120 items; the 25% budget is too small for any decision
there (mostly "undecided"), as expected; reported only.

**Verdict by the rules: not feasible.** v1 passes only on the data it was built on. v2 passes on one of three.
Diagnosis (not a rescue): with 70 options the funnel stops far too early (0.1-0.3% of brute force) and is
overconfident. Wrong answers cluster where the current setup is near the top: it switches to an option that
looked best after a few questions by luck (the "winner's curse" from comparing many options at once).
With 16 options this did not show. Paired testing (v2) cut wrong answers by more than half on all three HELM
sets but was too cautious on our sweep.
Untouched public data for any future attempt: HELM "lite" (95 models on several tasks), HELM "mmlu" (81).

## D26: last attempt, funnel v3 on untouched HELM lite data (`runs/replay_d26.txt`) — NOT FEASIBLE; project stops

| Data | Options | v3 right / wrong / undecided, median evals | v2 | v1 |
|---|---|---|---|---|
| Our sweep | 16 | 39.4 / 0.0 / 60.6%, 25.0% — fail | 53.9 / 0.4 / 45.8% — fail | 96.7 / 1.2 / 2.1% — PASS |
| HELM lite MMLU | 95 | 87.8 / 0.3 / 11.8%, 3.4% — fail | 82.8 / 11.2 / 6.0% — fail | 72.3 / 26.2 / 1.5% — fail |
| HELM lite MedQA | 95 | 93.3 / 0.0 / 6.7%, 1.5% — fail | 90.3 / 2.8 / 6.8% — fail | 82.8 / 16.0 / 1.2% — fail |
| HELM lite commonsense | 95 | 73.8 / 0.0 / 26.2%, 11.7% — fail | 69.7 / 2.8 / 27.5% — fail | 93.3 / 6.0 / 0.7% — fail |

LegalBench, math and GSM were excluded by the D26 data rules (too few models with 90% of questions).
**Verdict by the rules: not feasible.** What was learned: the correction for many options works for safety.
v3 was almost never wrong (0.0-0.3%), but it says "can't tell" too often (7-61%). The trade-off between being
wrong and being undecided did not reach the bar (>= 95% right, <= 3% wrong, <= 10% undecided) on any dataset.
The earlier efficiency claims (7-14% of brute force) came from a 16-option setting and do not hold up with
70-95 options.
