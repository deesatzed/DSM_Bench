# PairBench — decisions

Decisions the owner has made. Changing any of these needs the owner's approval.
Brainstorm notes (`pretask.md`, `pretht.md`) are background only, not a spec.

## D1. Objective (agreed 2026-12-07)

> Given a task type and a developer's current model setup, recommend the few
> generator + decision-model configurations most likely to beat it, and how many
> decision agents per role are worth paying for. Run only a small fraction of all
> combinations, then confirm the recommendation by testing it.

The benchmark is not the product. Benchmark runs are the data that trains the
recommender and proves it works.

Why: new generative and decision models arrive weekly (OpenRouter on 2026-12-07:
472 text-output models, 48 decision models). Developers keep their current
combination and swap one or two models, so they never explore the full range.

## D2. Method shape (agreed 2026-12-07)

A funnel, cheapest stage first:
1. Rule filters: context window too small for the evidence, unsupported input type,
   over price/speed cap, unpinnable `~latest` alias. Each exclusion records a reason.
2. Learned predictor: a predicted score *range* for each surviving configuration,
   from model metadata plus all earlier runs.
3. Monte Carlo selection: sample plausible outcomes, estimate each configuration's
   probability of beating the developer's current setup, test the most promising
   or most informative.
4. Run, update, repeat. Stop when the estimated chance that any untested
   configuration beats the current one by the chosen margin is below a threshold.
5. Elbow prediction: measure 1, 2, 3 decision agents, measure how much their errors
   overlap, fit the curve, and predict where adding agents stops helping. To be
   tested; may not hold when agents have different roles.

## D3. First deliverable (agreed 2026-12-07)

A one-time proof that the shortcut works, on one task type: does the funnel find
the same winner as a much larger reference sweep while running far fewer
configurations?

## D4. Tasks come from us first (agreed 2026-12-07)

Our own simulated task types first, because the ground truth is known.
Developers bringing their own test cases come later.

## D5. Success measure (agreed 2026-12-08)

Primary score is the matched-pair success rate: a pair counts only when both twin
cases are answered correctly.

Token limit and minimum gain (owner, 2026-12-08):
- In our experiments there is no real limit. Provisional caps exist only to stop
  runaway calls; they are labelled in the code and raised when an experiment needs it.
- Every run records actual tokens, cost and time, so any limit can be applied afterwards.
- In the product, the token or cost limit and the minimum gain worth switching for
  are inputs each developer gives per task. They depend on the task and on model prices.
  Results are reported across a range of thresholds rather than one fixed value.

## D6. First task type: disrupted-plan recovery (agreed 2026-12-08)

## D7. Baseline to beat: AgentOpt selectors (agreed 2026-12-08)

Matrix UCB-E and Arm Elimination (PRIOR_ART.md). Our funnel must find the reference
winner with fewer evaluations.

## Model picks (2026-12-08, owner's, in git-ignored `.env`)

- Decision: liquid/d1.3-ultra, microsoft/microsoft-decision-1.1, google/gemini-decision-1
- Generators: z-ai/glm-5.4, amazon/ergo-1.0, google/gemini-4-hydrogen

## D8. Spending rule for model choice (owner, 2026-12-08)

Until the method is nailed down, no models priced at $40 per million output tokens
(or similar top-tier pricing). Difficulty probes use x-ai/grok-4.7 plus the three
generators in `.env`.

## D9. Stress ladder approved (owner, 2026-12-09)

Find where accuracy drops by raising one dial at a time: number of venues, irrelevant
messages, components stacked on several facts, number of facts that must all hold,
and reasoning components (arithmetic, time arithmetic, multi-hop, insufficient
evidence, combined plans). Same four probe models as batch 1.

## D10. Blind human check is done by the owner (2026-12-09)

## D11. Regional wording included, with the locale stated in the case (owner, 2026-12-09)

## D12. Decision agents 2-7: roles, tested in a small designed experiment first (owner, 2026-12-09)

Test both (a) the same decision model in different roles and (b) different models
mixed across roles. Before any large sweep, run a small, deliberately designed set
of experiments that separates the effect of role from the effect of model.

Owner choices for the line-up experiment (2026-12-09): run it with both the strongest and
the weakest generator from the stress ladder; the generator makes the final call.

## D13. Ramp rule (owner, 2026-12-11)

A portable ramp makes a stepped entrance step-free. It cannot replace a lift: when the lift is not
staffed, the upper floor is not step-free. Implemented as rules version 2 (`Case.rules = 2`, world.py).
Case sets made before this keep rules version 1 and grade exactly as they were run.

## D14. Rule coverage and item audit before trusting results (owner, 2026-12-11)

METHOD_REVIEW.md M1 and M2 approved. Every rule the solver applies has an id and a sentence, and
tests/test_rules.py fails if a case omits one its answer depends on. Rules-v2 cases state every rule
every time, so a rule's presence is never a hint. The owner blind-checks samples (D10).

## D15. Model selection rule (owner, 2026-12-11; price cap provisional)

Written before results are seen. Candidates must:
- have passed the harness screen;
- be listed on OpenRouter within 90 days of the run date;
- not be a `~` alias;
- cost at most $0.60 per million output tokens (the provisional cap; the owner may change it).

Take one model per company: the most recently listed. Tiers come from measured ability on
calibration items. Evaluation uses held-out items only. No hand edits to the resulting list.

## D16. Spending: small cheap tests first (owner, 2026-12-11)

Run small tests with inexpensive models first. The owner raises the key limit only once those show
the method is sound. Every paid run has its own --max-cost cap.

## D17. Paired protocol v2 (owner, 2026-12-12)

- The harness gives the decision model the user's message and all the records itself; the generator writes
  questions only (no `state`). The answer options are not shown to the decision model.
- The question validator mirrors the decisions API: score questions have 2–10 levels, choice questions at least
  2 options, every question has a non-empty instructions string.
- A rejected question set gets one retry carrying the validator's message. The retry's cost counts toward the
  paired arm; the retry rate is reported.
- Results from the 2026-12-11 trial used protocol 1 and are not pooled with protocol 2.
- Rerun: unseen pairs w10–w14 of each stress_v3 setting (20 pairs), same generators and arms, cap $0.55.

## D18. Choosing generators and the decision model for a trial (written 2026-12-12, before the run)

- Generators come from the D15 panel, using pilot runs A and B (pairs w0–w4, not reused in trials).
- A decision model can only show a gain where the generator alone sometimes fails, and the test has the most
  power when the generator is right about half the time. So: rank fully graded panel models by how far their
  solve rate on the two hard settings (Y3, Y4; 20 pair results over both runs) is from 50%. Take the two closest;
  break ties on lower pilot cost.
- Result: minimax-m3.1-flash (10 of 20, 50%), then claude-haiku-5.5 and lingsante-3.1-air-vl (13 of 20 each);
  haiku is cheaper (0.046 against 0.058 per run). Bonsai (2 of 20) is dropped: it fails nearly every hard pair,
  so a gain from a decision model is too unlikely to measure.
- Decision model: one only, to fit the budget. liquid/d1.3-ultra, the lowest decision-call cost in trial v2
  (0.0034 against 0.0040 and 0.0090). Chosen on cost, not on its scores.
- Pairs: only the hard settings, hardest first. Y4 w10–w19, then Y3 w12–w19 (18 pairs). None of these has been
  graded before. Arms: solo, vote3, paired with liquid. Cap 0.70 (key has 0.85).
- Leading questions (questions naming a venue) are measured from the raw logs, not forbidden, so the protocol
  stays as in D17.

## D19. Token cap raised; trial stopping leaves room for in-flight calls (owner, 2026-12-12)

- GEN_MAX_TOKENS raised from 16,000 to 32,768 per generator call: the lowest maximum output of the D15 panel
  models (lingsante-3.1-air-vl), so one cap fits all of them except scaledown/summarize (4,000).
  Reason: in the hard-pairs trial 10 minimax answers stopped at 16,000, so its scores measured the cap.
  Results before this date used 16,000 and are not pooled with later ones.
- run_trial.py now stops when reported spend plus (running jobs x largest job cost so far) reaches the cap,
  because calls already running finish after a stop (overshoot was up to 11%).

## D20. Reference sweep with the added funds (written 2026-12-12, before any spend; owner: "use it wisely")

Funds: key limit_remaining 10.07, expires 2026-12-16T16:15Z. Planned caps total 9.0, leaving 1.07 unspent.
All runs at GEN_MAX_TOKENS 32,768 (D19), protocol 2 (D17), on stress_v3 (80 pairs).

- Stage 0, check (cap 0.40): the stage 1 job list run with a small cap. Sample-major, settings-interleaved
  order, so it covers the first pairs of all four settings for all 16 panel models. Checks the new cap, refusal
  and cut-off rates, and the cost of the three models never reached (gpt-6-luna, ripple-65b-preview,
  muse-ember). Its results are kept and resumed into stage 1, so nothing is spent twice.
  Go/no-go: stop and report to the owner if any model is refused on more than half its calls, or more than
  10% of answers stop at the token cap.
- Stage 1, solo sweep (cap 6.0 including stage 0): all 16 D15 panel models, every pair, 2 independent samples
  (scripts/run_sweep.py). Ground truth for the funnel replay and run-to-run noise. A cost stop leaves a
  balanced set (same pairs for every model).
- Stage 2, decision-model test (cap 3.0): generators whose stage 1 pair success on Y3+Y4 (both samples) is
  between 25% and 85%; up to 3, cheapest stage 1 cost first. On Y3+Y4 pairs: a third solo sample (vote3 uses
  samples 0-2) and a paired run with liquid/d1.3-ultra (lowest decision-call cost, D18). The selection is made
  by the rule from stage 1 numbers, not by hand.
- Stage 1 data are not pooled with runs at the old 16,000 cap.

## D21. Confirmation test: gpt-6-luna with liquid (owner approved 2026-12-13; written before the run)

- Hypothesis from D20 stage 2 (luna + liquid 40/40 against luna alone 34/40, p 0.031, one of six tests).
- New items: cases/stress_v3b, 80 never-used hard pairs (Y3_split_mid and Y4_split_top, worlds 20-59), same
  generator, rules v2. Generated before any luna result on them.
- Generator openai/gpt-6-luna; decision model liquid/d1.3-ultra; protocol 2 (D17); token cap 32,768 (D19).
- Arms: 3 solo samples (solo = sample 0; vote3 = majority of all 3) and 1 paired run, per case.
- Primary test (only one): paired against solo, matched-pair success, exact two-sided McNemar, alpha 0.05.
  Confirmed only if paired is ahead and p < 0.05. Secondary, reported but not a claim: paired against vote3.
- Cap 1.20 (key has 2.17). Jobs run pair by pair, so a stop leaves complete comparisons.
- Outcome (2026-12-13): not confirmed. Paired 69/80, solo 70/80, p 1.0 (PILOT_RESULTS.md).

## D22. Funnel v1 and "how many answers to combine" (owner approved 2026-12-13; written before running)

Funnel v1 = v0 plus two changes, parameters fixed here and not tuned:
- Indifference zone z = 0.02 around the margin m = 0.05. Recommend switching when the leader is 95% likely to
  beat the current setup by at least m - z; keep the current setup when it is 95% likely that nothing beats it by
  more than m + z. Graded right if a switch is to a configuration truly better by at least m - z, or a keep when
  nothing is truly better by m + z or more; inside the zone either answer is right.
- Developer budget cap: 25% of brute-force evaluations. At the cap, report the leader and the estimated chance
  it beats the current setup by m, labelled "undecided at budget".
- Test data: the same reference sweep, because no other sweep exists. Labelled as such; a clean test needs a new
  sweep.

How many answers to combine (D2 step 5, elbow idea), first test, no new calls:
- Prediction from 2 answers per pair (available for all 16 models). Amended before any run (the per-pair
  (k+1)/(n+2) estimate would cap a pair answered right twice at 0.75): fit a beta-binomial across the model's
  pairs from the counts of right answers (0, 1 or 2 of 2) by the method of moments; predicted majority-of-3
  success = E[3p^2 - 2p^3] under the fitted Beta. Pair-level approximation: votes are really taken per case.
- Checked against the measured majority-of-3 wherever 3 answers exist: luna, minimax, lingsante on stress_v3
  Y3+Y4 (40 pairs), and luna on stress_v3b (80 pairs, prediction from samples 0 and 1).

## D23. Fresh test: majority-of-3 prediction v2, and the new DeepSeek release (owner approved 2026-12-14; written before the run)

Owner asked whether deepseek/deepseek-v4.1-flash-1214 and cloudflare/clef-2 change costs or results, then said
proceed with the added funds (key: 5.497 left, expires 2026-12-16T16:15Z).
- cloudflare/clef-2: CORRECTION. It is in the catalog; the default /models list omits decision-output models
  and only `?output_modalities=all` shows them. See D24.
- deepseek-v4.1-flash-1214 lists at 0.15 in / 0.60 out per million tokens; the panel's -1017 lists at 0.026 /
  0.26 (5.8x input, 2.3x output). -1017 was 2nd of 16 in the sweep (76 and 75 of 76 pairs).

Cases: cases/stress_v3c, 40 new pairs (Y3, Y4; worlds 60-79), no overlap with stress_v3 or stress_v3b; all
80 cases pass the rule-stated and answer checks.
Run: run_sweep.py, 3 independent samples, models minimax-m3.1-flash and mimo-v2.6-flash (most run-to-run flips
among good models, so most to gain from voting), deepseek-v4.1-flash-1017 and -1214. Cap 2.50.

Voting predictor v2 (scripts/analyze_voting_v2.py, frozen now): per case, Beta posterior from 2 answers, plus q =
how often two wrong answers are identical; majority-of-3 right = 3p^2 - 2p^3 + (1-q) p (1-p)^2; pair = product.
Development check on the data v1 was built on (runs/voting_v2_dev.txt): errors -0.037, -0.004, -0.038, -0.066
(v1: -0.078, -0.032, -0.100, -0.053). Not a clean test.
Clean test: predict from samples 0 and 1, measure majority of samples 0-2, all 4 models. Pass if the prediction
falls inside the 95% Wilson interval of the measured score for every model. v1 is reported alongside.

DeepSeek comparison: pairs right per sample for -1214 vs -1017, exact McNemar on matched pairs (samples 0-2
pooled as 120 matched pair-samples is not independent, so the test uses sample 0 only; other samples reported),
plus measured cost per answer and output tokens. Answer to the owner's question = these measured numbers.

**Outcome (2026-12-14, PILOT_RESULTS.md):** v2 inside the interval for 4 of 4 models (2 of them trivially, at
100%). DeepSeek 1214 = 1017 on every matched pair; 10% cheaper per answer, half the output tokens. 43 of 240
1214 calls refused by rate limits.

## D24. Clef 2 as a decision model (owner asked 2026-12-14; written before the run)

cloudflare/clef-2 is a decision model (state + typed questions -> probabilities), 0.24 per M input tokens, the
highest-priced decision model in the catalog (liquid/d1.3-ultra 0.042). Our decision prompts are ~2,350 tokens;
its limit is 65,536. Catalog search fixed: always query /models?output_modalities=all.
- Generator openai/gpt-6-luna (D21 generator); cases stress_v3c (40 fresh pairs, not used with luna).
- Arms: solo x3 (solo = sample 0, vote3 = majority), dsm:liquid/d1.3-ultra, dsm:cloudflare/clef-2. Protocol 2.
- Test: each paired arm against solo and Clef 2 against liquid, exact McNemar on matched pairs. One look,
  no follow-up tuning. Measured cost per arm reported. Cap 1.00 after a 1-pair smoke.

**Outcome (2026-12-14):** solo 38/40, vote3 40/40, liquid 36/40, Clef 2 34/40; Clef 2 vs liquid p 0.688. Clef 2
not better; its decision step cost 6x liquid's.

## D25. Salvage Phase 1: is the funnel feasible? (owner approved 2026-12-14; written before any replay)

No API spend. Question: does the funnel's "switch / keep / can't tell" answer hold up on data it was not built on?
Data (all real, already measured):
- Development: reference sweep stage 1 (16 models x 80 pairs x 2 samples), the data v0/v1 were built on.
- Held-out, public: HELM "capabilities" per-question scores (crfm-helm-public bucket, all releases v1.0-1.15;
  later release wins on duplicates), 70 models each on GPQA (446 questions), MMLU-Pro (1000), Omni-MATH (1000).
  Right = chain_of_thought_correctness = 1 (GPQA, MMLU-Pro); omni_math_accuracy >= 0.5 (Omni-MATH: 2.3% of
  scores are fractional judge averages). Kept in data/public/ (git-ignored; code Apache-2.0, data license not
  stated). Every evaluation costs 1 unit (HELM gives no prices). Questions missing for any model are dropped.
- Held-out, ours (reported only, too few options): D21 (luna: solo, vote3, +liquid; 80 pairs), D23 (4 models,
  40 pairs x 3), D24 (luna: solo, vote3, +liquid, +Clef 2; 40 pairs).
Methods, parameters unchanged from D22 (margin 0.05, zone 0.02, 95%, budget 25% of brute force):
- v1: funnel_v1 as committed.
- v2 (paired): every option answers the same questions in the same random order; the current setup answers each
  question any challenger has reached. Stop rule uses paired differences (Dirichlet over "only challenger right /
  only current right / same" on shared questions). Choice of next option: Thompson sampling as v1.
- Both: the stop check runs every 8 evaluations or every 1% of evaluations so far, whichever is larger (speed;
  70 options). Truth = full-data rates. Graded as D22.
- Current setup: every option on the sweep (100 orderings); on HELM, 20 options evenly spaced by true rank
  (30 orderings each).
Pass rules (per dataset): right >= 95%, wrong <= 3%, undecided <= 10%, median evaluations <= 25% of brute force.
- FEASIBLE if v1 or v2 passes on the sweep AND on at least 2 of 3 HELM datasets. Otherwise Phase 2 does not start
  and the project ends at the write-up.
- v2 replaces v1 if, on at least 2 of 3 HELM datasets, its median evaluations are lower and its wrong rate is
  no more than 1 point higher.

**Outcome (2026-12-14, FUNNEL_REPLAY.md):** NOT FEASIBLE by the rules. v1 passes only on the sweep it was built
on (wrong 12-20% on HELM); v2 passes on Omni-MATH only. Phase 2 does not start. Cause: winner's curse with
70 options; stops after 0.1-0.3% of brute force.

## D26. Last attempt: funnel v3 on untouched public data (owner approved 2026-12-14; written before download)

Owner: one last free attempt, then stop whatever the result. No API spend.
Method v3 (pairbench/funnel.py funnel_v3, frozen with this commit): v2's shared questions, plus a correction
for comparing many options at once. Normal approximation to the paired-gain posterior;
- switch if the leader's P(gain > 0.03) >= 1 - 0.05 / (number of challengers);
- keep if the sum over challengers of P(gain > 0.07) <= 0.05;
- choosing what to test: half Thompson sampling, half the challenger most likely to beat the current setup by
  0.07. Margin, zone, budget (25%) and check timing as D25.
Toy sanity check only (3 made-up options, not data): right on all 3 current setups.
Test data, never used before: HELM "lite" (crfm-helm-public, all releases, later release wins). Tasks scored right
or wrong: mmlu (exact_match), med_qa (exact_match), legalbench (quasi_exact_match), math
(math_equiv_chain_of_thought), gsm (final_number_exact_match), commonsense (exact_match); value >= 0.5 = right.
A task's subsets are pooled; item = subset + instance id. Models missing more than 10% of a task's items are
dropped, then items missing for any remaining model are dropped. A task is used if >= 30 models and >= 200 items
remain. Current setups: 20 evenly spaced by true rank, 30 orderings each.
Pass rules per dataset as D25 (right >= 95%, wrong <= 3%, undecided <= 10%, median evaluations <= 25%).
FEASIBLE if v3 passes on our sweep AND on more than half of the HELM lite tasks used. v1 and v2 are reported
alongside. If not feasible, the project stops at the write-up (owner, 2026-12-14).

**Outcome (2026-12-14):** NOT FEASIBLE. v3 passed 0 of 3 HELM lite tasks and failed our sweep: almost never
wrong (0.0-0.3%) but undecided 7-61%. Project stops.

## Open (need the owner's input)

- None at the moment.

## D27. Tree Stage 1 on CLINC150 (owner approved 2026-12-15; written before the run)

The owner reopened paid work for this one test (the project stays stopped otherwise).
- **Plan:** DESIGN_TREES.md "Stage 1 paid plan on CLINC150", as written, except for the cap.
- **Model:** liquid/d1.3-ultra (owner pick, from the live catalog on 2026-12-15).
- **Cap:** the key's remaining balance, measured just before the run: $3.504. The owner asked for the balance
  rather than $0.50. Cost by formula is still 1,652 × $0.000108 = $0.18.
- **If the probe shows a choice question can't take 11 or 16 options:** split the fork and continue (owner).
- **Sample:** 550 CLINC test queries, seed 0, 3 per in-scope intent + 100 out-of-scope, drawn before any call.
- **Prompts:** fixed and mechanical, built from the label names only. No tuning on test queries.
- **Judged by:** the pre-set graph (in-scope accuracy against out-of-scope caught), with the free classifier's
  curve drawn on the same 550 queries. Reported with cost and seconds per query. No pass mark.

**Outcome (2026-12-15, runs/clinc_tree/2026-12-15T065111/report.txt and graph.png):** probe: 11- and 16-option
choice questions both accepted, so no split was needed. 1,650 calls, 0 failed. Measured spend $0.0190.
On the same 550 queries:

| Method | In-scope accuracy (95% Wilson) | Out-of-scope caught (95% Wilson) | Cost per query | Median seconds per query |
|---|---|---|---|---|
| free classifier | 90.4% (87.4–92.8) | 16.0% (10.1–24.4) | $0 | — |
| tree, top branch, 2 calls | 96.2% (94.0–97.6) | 69.0% (59.4–77.2) | $0.0000296 | 0.28 |
| tree, top 2, 3 calls | 96.4% (94.3–97.8) | 76.0% (66.8–83.3) | $0.0000345 | 0.29 |

Fork 1 (domain) right 98.9% of the time. **"Beaten outright" on the pre-set graph:** every point on the tree's
cut-off curve is above and right of the free classifier's curve (e.g. at cut-off 0.6, tree 93.8% / 92% caught;
free classifier 74.0% / 94%).
**Not yet shown:** (1) tree against ONE flat decision call (151 options); this is the real tree-or-no-tree test.
(2) Tree against a generator alone. (3) Possible training-data contamination: CLINC150 has been public since 2019.
(4) Only 100 out-of-scope queries, hence the wide intervals.

## D28. Tree vs one flat call on CLINC150 (owner approved 2026-12-15; plan written before any spend)

**Question:** does the tree structure itself add value, or does one decision call choosing from all 151 options
(150 intents + "none of these") do as well?
1. **Probe (1 call):** one 151-option choice question on a validation query. If the API rejects it, stop and
   report; there is no flat test to run.
2. **Run:** the same 550 queries (`runs/clinc_tree/2026-12-15T065111/sample.json`), the same model
   (liquid/d1.3-ultra), one call each. Options are the intent names, mechanical as before, plus "none of these".
3. **Cost by formula, after the probe:** 550 × the probe's measured cost per call. Measured price so far is
   $0.042 per million input tokens (the fork-1 call: 587 tokens, $0.0000247). **Cap:** the key's balance, $3.488.
4. **Judged by:** the same pre-set graph. Flat call's cut-off curve against the tree's (top 2) and the free
   classifier's, plus cost and seconds per query. "Beaten outright" means above and right of the other curve.
   Otherwise the owner judges from the graph.
5. **Data sent out:** CLINC queries only (public, CC BY 3.0).

**Outcome (2026-12-15, runs/clinc_flat/2026-12-15T081835; report and graph in runs/clinc_tree/2026-12-15T065111):**
the 151-option question was accepted. 550 calls, 0 failed. Measured spend $0.0155 (including the probe).

| Method (same 550 queries) | In-scope accuracy | Out-of-scope caught | Cost per query | Median seconds |
|---|---|---|---|---|
| tree, top 2 (3 calls) | 96.4% | 76% | $0.0000345 | 0.29 |
| one flat call (151 options) | 96.7% | 82% | $0.0000282 | 0.16 |

Paired over all 550: tree right 510, flat right 517 (tree-only right 11, flat-only right 18; exact McNemar p = 0.265).
Neither curve is above and right of the other everywhere: at the highest catch rates the tree reaches 97–98%
caught (at 84–91% in-scope), which flat does not. **Conclusion:** on CLINC150 the tree structure adds no measured
accuracy, and costs more and takes longer than one flat call. What helped was the decision model itself, not the tree.

## D29. CUAD: whole contract vs split-and-combine (owner approved 2026-12-15; plan written before any spend)

**Question:** on long, attorney-labelled contracts, does splitting each contract into parts beat reading it whole in
one decision call, and do either beat the free classifier's per-flag scores (DATASETS.md)? This is the owner's
"generator splits the task into components" idea (pruning A), on a task where one call may be too long to read well.
- **Data:** CUAD v1, all 510 contracts (public SEC filings, CC BY 4.0), 33 yes/no flags. The question per flag is
  CUAD's own category description, verbatim (no tuning).
- **Model:** liquid/d1.3-ultra (as D27/D28; input limit 65,536 tokens per the catalog).
- **Probe (2 calls):** (a) one median-length contract with all 33 flags as yes/no questions in one call; this
  measures tokens per character and whether 33 questions fit in one call. (b) The longest contract, to see how
  the length limit is enforced.
- **Arm W, whole:** one call per contract, 33 yes/no questions. Contracts rejected for length are recorded and
  excluded from both arms' comparison.
- **Arm S, split:** each contract cut at paragraph breaks into parts of up to 8,000 characters. One call per part,
  same 33 questions. Contract score per flag = the highest part's probability (code, no model).
- **Cost by formula after the probe:** (total characters ÷ measured characters per token) × $0.042 per million,
  plus question overhead per call, for each arm. Total contract text is 26,807,133 characters. **Cap:** key balance,
  $3.47. If the formula exceeds the balance, stop and report before running.
- **If 33 questions don't fit in one call:** use the largest number that fits, redo the formula, and continue only if
  it is within the balance.
- **Judged by:** per-flag ROC AUC for W, S and the free classifier, shown as a pre-set graph (33 flags, three
  markers each), plus cost and seconds per contract. Owner judges; "beaten outright" means higher AUC on most
  flags at no more cost.

**Outcome (2026-12-15, runs/cuad/2026-12-15T093253_W/report.txt and graph.png; S calls in runs/cuad/2026-12-15T093345_S):**
probe: 33 questions fit in one call; limit 65,536 tokens or 250,000 bytes (9 contracts too long for arm W).
Rate limits (HTTP 429) hit 44 W calls and 496 S part calls, plus 1 timeout; all were retried once, slowly, and
all succeeded. Measured spend: W $0.267, S $0.588 (key balance 3.47 → 2.634).
Compared on the 501 contracts arm W could read:

| Method | Median AUC over 33 flags | Flags beating the free classifier | Cost per contract | Median seconds per contract |
|---|---|---|---|---|
| free classifier (5-fold) | 0.870 | — | $0 | — |
| W, whole contract, 1 call | 0.973 | 33 of 33 | $0.000534 | 0.46 |
| S, split into ≤8,000-char parts | 0.974 | 33 of 33 | $0.001063 | 0.32 (parts side by side) |

S higher than W on 20 of 33 flags (sign test p = 0.296): no measured accuracy difference. S costs about twice as
much (the 33 questions are re-sent with each part), but handles contracts of any length; W cannot read the 9 longest.
The free classifier's six hardest flags (AUC 0.70–0.78) are 0.90–0.98 for both arms.
**Conclusion:** the decision model reads attorney-defined flags far better than the free classifier, for about a
twentieth to a tenth of a cent per contract. Splitting the task into parts added no accuracy; it is only needed when
a document exceeds the model's input limit.
**Caveat:** CUAD has been public since 2021, so training-data contamination is possible and untested.

## D30. Contamination checks (owner: "proceed", 2026-12-15; written before any spend)

**Question:** were D28/D29's gains partly memory of public test data rather than reading?
Model liquid/d1.3-ultra. Cap: key balance $2.634. Formula from measured per-call costs: about $0.11 in all.
1. **CUAD title only (510 calls):** the same 33 questions, but the model sees only the contract's title, not its
   text. Compared with a free classifier trained on titles only (5-fold), which measures what titles legitimately
   reveal. If the model on titles alone scores far above the title-only free classifier, or near its full-text
   score, that points to memory.
2. **CLINC exact vs reworded (550 calls):** the same 550 requests, changed by fixed code only (lower-case; strip
   the final ? or .; prefix "quick question: "). Labelled here as perturbed real text. Flat 151-option call as in
   D28, paired against D28's answers (exact McNemar). Memorised exact strings would drop clearly.
3. **Banking77 (3,080 calls):** a second routing dataset not yet used with the model. A flat 77-option call against
   the free classifier's 89.4%. Also public (2020), so this checks consistency, not freshness.
Judged by the owner from the numbers. No fixed pass mark.

**Outcome (2026-12-15, runs/contam/report.txt):** measured spend $0.121; key remaining $2.497.
1. **CUAD, title only** (502 of 510 answered): the model's median AUC was 0.707; the title-only free classifier's
   was 0.692 (model higher on 21 of 33 flags, p = 0.163). Both are far below the model's 0.973 on full text. No
   sign that the model knows CUAD's labels without reading.
2. **CLINC, exact vs reworded** (550): 517 against 521 right (3 right only on the exact text, 7 only on the
   reworded; p = 0.344). No drop, so no sign of memorised exact strings (a mild rewording; a weak test).
3. **Banking77** (3,078 of 3,080 answered): the model was right 91.8%, the free classifier 89.4%, on the same
   queries. The model alone was right on 206, the free classifier alone on 130 (McNemar p < 0.0001); both were
   wrong on 121. The model's margin is real but smaller than on CLINC (+2.4 points against +6.3).
Also checked, for free: CUAD's question-format labels agree with its yes/no answer sheet on 16,564 of 16,566
(contract, flag) pairs.
