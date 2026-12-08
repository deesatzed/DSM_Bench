# PairBench — progress

Read this file, DECISIONS.md, and `git log` before doing anything after a restart.

## Open
- [ ] O1 in DECISIONS.md: definition of "beats" and the smallest gain worth switching for
- [ ] Check AgentOpt code license before reusing its selectors as a baseline
- [ ] Verify AgentOpt numbers marked *(unverified)* against the PDF
- [ ] Simulator + grader for the first task type, including matched scenario pairs
- [ ] Reference sweep (ground truth for the shortcut)
- [ ] Funnel v0: rule filters → predictor → Monte Carlo selection → stopping rule
- [ ] Elbow predictor from 1–3 agent runs, checked against the reference sweep's 1–7

## Done
- [x] 2026-12-08 Live smoke test: 3 decision models × 1 matched scenario pair, 6/6 calls HTTP 200 (scripts/smoke_decisions.py, runs/smoke/)
- [x] 2026-12-08 Owner's model picks in .env (git-ignored); all 6 IDs confirmed in live catalog
- [x] 2026-12-07 Objective, method shape, first deliverable, and task source agreed (DECISIONS.md D1–D4)
- [x] 2026-12-07 Prior-art check (PRIOR_ART.md)
- [x] 2026-12-07 Decisions API documentation read (NOTES_decisions_api.md)
- [x] 2026-12-07 git repository created
