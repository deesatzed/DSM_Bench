# PairBench — progress

Read this file, DECISIONS.md, and `git log` before doing anything after a restart.

## Status: STOPPED 2026-12-14 (D26). Items below are left as they were, for the record.

## Open
- [ ] Tree redirect (owner exploration, free steps only, DESIGN_TREES.md): learned-tree oracle check done
      (scripts/oracle_tree.py: 94.6% of test cases right at depth 8, ~4 questions/venue, with perfect answers).
      Real public tasks found and profiled (DATASETS.md): CUAD (flagging), CLINC150 and Banking77 (routing);
      CFPB unusable (narratives removed Sept 2026). Free baselines done (scripts/free_baselines.py):
      CLINC tree 91.4-91.7% vs flat 91.0% in-scope; out-of-scope is the weak spot. Paid stage 1 plan drafted
      in DESIGN_TREES.md. D27 RUN 2026-12-15 ($0.019): tree beat the free classifier outright (in-scope 96.4% vs
      90.4%; out-of-scope caught 76% vs 16%). Open: flat single decision call (151 options), generator-alone
      baseline, contamination check, CUAD.
      D28 RUN ($0.016): one flat 151-option call matched the tree (517 vs 510 of 550 right, p=0.265), cheaper and
      faster. On CLINC the tree adds nothing; the decision model is what helped.
      D29 RUN ($0.855): CUAD 33 flags, decision model median AUC 0.973 (whole) / 0.974 (split) vs free 0.870;
      beats free on 33/33 flags; split = whole (p=0.296), split costs 2x but handles over-long contracts.
      Written up for the partner in FINAL_REPORT.md (2026-12-15). D30 contamination checks ($0.121): no sign of
      memory; Banking77 91.8% vs 89.4%. Independent review + conclusions in FINAL_REPORT.md. Open (not approved):
      cheap chat-model comparison, other decision models, pilot on owner's own data. Free checks 2 done: embeddings
      beat the model on Banking77 (93.8 vs 91.8%); model still far ahead on CUAD (0.973 vs 0.804) and on 'none of these'.
- [x] Salvage Phase 0: tag salvage-baseline.
- [x] Salvage Phase 1 (D25): funnel NOT FEASIBLE as designed on public HELM data (70 models); see FUNNEL_REPLAY.md.
- [x] D26 last attempt (v3, HELM lite, 95 models): NOT FEASIBLE. Project stopped 2026-12-14 by prior agreement.
- [x] AgentOpt license question avoided: baselines written from the papers, no code reused
- [ ] Verify AgentOpt numbers marked *(unverified)* against the PDF
- [ ] Make recovery cases harder: pilot showed all 3 generators solve v0 alone. Design in DIFFICULTY_DESIGN.md awaiting owner review (probe models, human checker, locale items)
- [ ] Task at ceiling for the 4 probe generators. Owner: both directions approved. Structural cases built (cases/stress_v2: add-ons, linked second room, budget interactions; 40 pairs) — not yet run
- [x] Scoring run: 189 of 194 models graded on 4 stress_v2 pairs (MODEL_SCREEN.md). 16 got 4/4.
- [x] Owner decided METHOD_REVIEW.md section 6 (D13-D16, 2026-12-11).
- [x] M1: rules v2 (ramp fixes entrance only), rule registry + coverage test (tests/test_rules.py; mutation check:
      removing the ramp sentence is caught in 48/48 cases). Legacy sets re-solve unchanged (760/760).
- [x] cases/stress_v3: 80 pairs (20 per setting), rules v2. 11 pairs need a ramp.
- [x] Blind check sheet v3_batch_cases.md judged unusable by the owner (full cases: ~30 venues, ~65 messages).
- [ ] Owner answer-key audit: human_check/v3_audit.md (12 items, one venue described two ways; key in
      git-ignored human_check/keys/v3_audit_key.json). Other venues are checked by code, not by a person.
- [~] Pilot (D16): ran twice (PILOT_RESULTS.md). 9 of 16 panel models fully graded; 6 pricier ones not reached
      at the 0.30 cap. Run-to-run: 26/184 pair results changed. Difficulty order now holds (Y1>Y2>Y3>Y4).
- [x] Panel finish runs: 13/16 fully graded; gpt-6-luna, ripple-65b-preview not reached (PILOT_RESULTS.md).
- [x] Decision-model pilot trial (PILOT_RESULTS.md): paired arms below solo, mostly because the question-writing
      step failed (token cap from copying records into state; malformed questions). vote3 16/16 vs solo 12/16 on minimax.
- [x] Paired protocol v2 (D17) applied and rerun on w10-w14 (PILOT_RESULTS.md). Question-step failures 57 -> 4.
      Cap reached after 12 of 20 pairs, all from the easier settings (Y1, Y2, two of Y3); minimax solo was 12/12.
- [x] Hard-pairs trial (D18, PILOT_RESULTS.md): 12 of 18 pairs; decision model helped neither generator
      (haiku solo 12/12, paired 9/11; minimax solo 9/12, paired 8/12).
- [x] Token cap raised to 32,768 (D19). Trial stop now leaves room for in-flight calls (run_trial.py only;
      score_models.py still stops late).
- [x] Funnel v0 replayed on existing panel data (13 models x 20 pairs x 2 runs), against
      AgentOpt-style baseline selectors written from the paper (no code reuse, so no license question).
- [x] Reference sweep (D20): stage 1 16 models x 80 pairs x 2 samples, all graded; stage 2 decision-model test on
      3 rule-chosen generators (PILOT_RESULTS.md). luna + liquid 40/40 vs solo 34/40 (p 0.031, not significant
      after correcting for 6 tests); vote3 38/40 at lower cost. Spent 7.913 of 9.0 planned.
- [x] D21 confirmation on 80 new hard pairs (cases/stress_v3b): NOT confirmed (paired 69/80, solo 70/80, vote3 74/80).
- [x] Leading questions measured: 2 of 72 minimax and 4 of 64 bonsai question sets name a single venue.
- [ ] Key expires 2026-12-16T16:15Z (3.520 left).
- [ ] Batch 1 answer key (human_check/answer_key.json) is public on GitHub; batch 1 can no longer be blind for others.
- [ ] Role quizzes (stage 1) on 3 difficulty levels — held until owner reviews spending
- [ ] Role experiment (D12): design approved (strongest + weakest generator; generator makes final call). Stage 1 quizzes built (pairbench/roles.py, scripts/run_roles.py; 1-pair live smoke OK, 18/18 calls). Next: run on 3 difficulty levels chosen from the ladder
- [ ] Owner blind check (D10) of human_check/batch1_cases.md (24 items); answer key in human_check/answer_key.json
- [ ] Batch 2 components (A6, A8, A10, B3, B4, B5, B7, C1, C2, C3, C5, C6, C7)
- [ ] Decide the roles for decision agents 2-7 (needed before any elbow measurement)
- [x] Funnel v0 offline replay (FUNNEL_REPLAY.md): finds a top model 99-100% of the time with 13-14% of
      brute-force evaluations; UCB-E needs about twice that, Arm Elimination 87%. D1 form: 99.8% right decisions,
      median 10.6% of brute force, but setups whose gap to the best is near the margin run to exhaustion.
- [x] Funnel v1 (D22) replay: 97.4% right, 1.4% undecided, median 6.5% of brute force, worst case capped at 25%.
      Same sweep as v0; a new sweep is needed for a clean test.
- [x] Majority-of-3 predictor from 2 answers (D22): right direction, 3-10 points low in all 4 checks.
- [x] Voting predictor v2 (D23): passed on 40 fresh pairs (4 of 4 inside the interval; only minimax and mimo
      informative). Next: test on more models and on 5-answer votes.
- [x] DeepSeek 1214 vs 1017 (D23): identical on every matched pair; 10% cheaper per answer. 43 calls rate-limited.
- [x] Clef 2 decision-model test (D24): 34/40 vs liquid 36/40 vs solo 38/40; not better, 6x liquid's decision cost.
- [ ] Record the serving provider per call (harness gap found in D23; ERROR_LOG.md).
- [ ] Funnel replay with decision-model configurations (needs paired data beyond 3 generators).
- [ ] Elbow predictor from 1–3 agent runs, checked against the reference sweep's 1–7

## Done
- [x] 2026-12-09 Model screening unit test: 236 models, 472 calls, cost 1.439 (MODEL_SCREEN.md)
- [x] 2026-12-09 House rule added for v2: linked rooms count as seating
- [x] 2026-12-09 Spending log (SPENDING.md); --max-cost stop on runner; cancelled-call crash fixed in both runners
- [x] 2026-12-09 Sarcasm and 'outta there by' templates reworded (ambiguous in stress_v1)
- [x] 2026-12-09 Stress ladder: 1280/1280 calls ran; pairs correct /160: ergo 160, gemini 160, grok 157, glm 154; hardest setting 10/10 for all (DIFFICULTY_DESIGN.md)
- [x] 2026-12-09 Boundary ambiguity fixed in stress rules: 'available until T' covers an event ending at T
- [x] 2026-12-09 Runner: refused calls are not graded; stops at key limit; --resume (ERROR_LOG.md)
- [x] 2026-12-08 Batch 1 probes: 959/960 correct across 4 models; isolated components are not hard (runs/probes/)
- [x] 2026-12-08 Batch 1 difficulty components (12) as hand-written templates: pairbench/recovery/prose.py; probes_v1 = 120 pairs on the same 10 worlds per component; 11/11 tests pass
- [x] 2026-12-08 Harness (pairbench/harness.py): solo and paired (generator writes questions -> decision model -> generator decides); truth never sent
- [x] 2026-12-08 Pilot 2 (144 runs, 2 pairs/tier): 140 correct, 4 invalid (all paired question-step format failures); every solo config 12/12. Cost 4.01 as reported by OpenRouter. runs/pilot/2026-12-08T080915
- [x] 2026-12-08 Pilot 1 (72 runs) exposed an answer-format prompt bug; fixed (ERROR_LOG.md)
- [x] 2026-12-08 Limits decided: provisional caps only in experiments; developer-supplied in product (DECISIONS.md D5)
- [x] 2026-12-08 Recovery simulator, exhaustive solver, grader, matched-twin generator (pairbench/recovery/); 8/8 tests pass; 60 pairs / 120 cases in cases/recovery_v0 (3 tiers × 20)
- [x] 2026-12-08 Live smoke test: 3 decision models × 1 matched scenario pair, 6/6 calls HTTP 200 (scripts/smoke_decisions.py, runs/smoke/)
- [x] 2026-12-08 Owner's model picks in .env (git-ignored); all 6 IDs confirmed in live catalog
- [x] 2026-12-07 Objective, method shape, first deliverable, and task source agreed (DECISIONS.md D1–D4)
- [x] 2026-12-07 Prior-art check (PRIOR_ART.md)
- [x] 2026-12-07 Decisions API documentation read (NOTES_decisions_api.md)
- [x] 2026-12-07 git repository created
