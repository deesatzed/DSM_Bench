# PairBench — progress

Read this file, DECISIONS.md, and `git log` before doing anything after a restart.

## Open
- [ ] Check AgentOpt code license before reusing its selectors as a baseline
- [ ] Verify AgentOpt numbers marked *(unverified)* against the PDF
- [ ] Make recovery cases harder: pilot showed all 3 generators solve v0 alone. Design in DIFFICULTY_DESIGN.md awaiting owner review (probe models, human checker, locale items)
- [ ] Task is at ceiling for the 4 probe generators (stress ladder). Owner to choose: add weaker/cheaper generators, and/or build structurally harder cases (C5 combined plans, add-on/budget interactions)
- [ ] Sarcasm templates read as conditions ('if evening ends at four'): grok treated one as unconfirmed. Reword or add to owner's blind check
- [ ] Role experiment (D12): design approved (strongest + weakest generator; generator makes final call). Stage 1 quizzes built (pairbench/roles.py, scripts/run_roles.py; 1-pair live smoke OK, 18/18 calls). Next: run on 3 difficulty levels chosen from the ladder
- [ ] Owner blind check (D10) of human_check/batch1_cases.md (24 items); answer key in human_check/answer_key.json
- [ ] Batch 2 components (A6, A8, A10, B3, B4, B5, B7, C1, C2, C3, C5, C6, C7)
- [ ] Decide the roles for decision agents 2-7 (needed before any elbow measurement)
- [ ] Reference sweep (ground truth for the shortcut)
- [ ] Funnel v0: rule filters → predictor → Monte Carlo selection → stopping rule
- [ ] Elbow predictor from 1–3 agent runs, checked against the reference sweep's 1–7

## Done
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
