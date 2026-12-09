# PairBench — progress

Read this file, DECISIONS.md, and `git log` before doing anything after a restart.

## Open
- [ ] Check AgentOpt code license before reusing its selectors as a baseline
- [ ] Verify AgentOpt numbers marked *(unverified)* against the PDF
- [ ] Make recovery cases harder: pilot showed all 3 generators solve v0 alone. Design in DIFFICULTY_DESIGN.md awaiting owner review (probe models, human checker, locale items)
- [ ] Task at ceiling for the 4 probe generators. Owner: both directions approved. Structural cases built (cases/stress_v2: add-ons, linked second room, budget interactions; 40 pairs) — not yet run
- [ ] Scoring run (4 stress_v2 pairs per screened model) is incomplete: 67 of 194 models scored, then a grader
      crash let ~980 unrecorded calls run (~5.95 lost, key exhausted at 16.39/16). Fixed (paid_pool, grader).
      To finish: owner raises key limit; resume with
      `score_models.py runs/screen/2026-12-09T115010/screen.jsonl stress_v2 X1_addons-w0,X2_split-w0,X3_split_mid-w0,X4_split_top-w0 --resume runs/raw/score_2026-12-09T180909.jsonl --max-cost X`
- [ ] Role quizzes (stage 1) on 3 difficulty levels — held until owner reviews spending
- [ ] Role experiment (D12): design approved (strongest + weakest generator; generator makes final call). Stage 1 quizzes built (pairbench/roles.py, scripts/run_roles.py; 1-pair live smoke OK, 18/18 calls). Next: run on 3 difficulty levels chosen from the ladder
- [ ] Owner blind check (D10) of human_check/batch1_cases.md (24 items); answer key in human_check/answer_key.json
- [ ] Batch 2 components (A6, A8, A10, B3, B4, B5, B7, C1, C2, C3, C5, C6, C7)
- [ ] Decide the roles for decision agents 2-7 (needed before any elbow measurement)
- [ ] Reference sweep (ground truth for the shortcut)
- [ ] Funnel v0: rule filters → predictor → Monte Carlo selection → stopping rule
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
