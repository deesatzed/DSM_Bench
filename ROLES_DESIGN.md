# Decision-agent roles — design (draft for owner review, 2026-12-09)

Owner decision D12: test the same decision model in different roles, and different models
mixed across roles, in a small designed experiment before any large sweep.

## Plain version

Before paying for big runs, give each decision model short quizzes, one quiz per job,
where we already know every right answer. That shows which model is good at which job,
and whether different models make the *same* mistakes. Then run a handful of team
line-ups chosen so that each model plays each job once. That separates "this model is
good" from "this job helps" from "mixing models helps".

## Roles (one job per decision agent)

Each role is a fixed question template the generator fills in. The decision model only
answers; it never sees the other agents' answers.

| Role | Asks | Decisions API type | Exact answer comes from |
|---|---|---|---|
| R1 Fact reader | "Do the records confirm venue X's lift is staffed until at least 15:00?" one question per venue × commitment | `noul` | the world's effective values and `unconfirmed` list |
| R2 Rule checker | "Under the house rules, which record about X counts?" (recency, undated conflict, hedges, the boundary rule) | `choice` | the policy applied to the world |
| R3 Skeptic | "Which commitment is most likely broken by booking X?" | `choice` over commitments + "none" | `check_plan` |
| R4 Arbiter | "Book X, or escalate?" given the generator's summary | `choice` | the solver |

R1–R3 have exact per-question answers. So their accuracy and calibration can be scored
directly, which is what makes this a set of unit tests and not only an end-to-end run.

## Stage 1: role unit tests (cheap, run first)

- Items: take the questions straight from the stress-ladder worlds. Generate them by
  template from the world so the truth is exact, at three difficulty levels taken from
  the ladder results (easy settings, the setting where accuracy first drops, and the
  hardest setting).
- Every decision model in `.env` answers every item in every role. There is no
  generator in the loop, so this measures the decision model alone.
- Measured per model × role: accuracy, calibration (does 0.8 mean right 80% of the
  time?), cost, and **error overlap between models** (when model A is wrong, how often
  is B wrong on the same item?).
- Error overlap is the input the elbow predictor needs (D2). Agents whose errors
  overlap gain little from being added; agents whose errors are independent gain more.

## Stage 2: line-up experiment (small, designed)

Fix the generator (owner picks which). Three decision models (M1, M2, M3) and three
roles (R1, R2, R3), with R4 played by the generator itself.

| Line-up | R1 | R2 | R3 | Tests |
|---|---|---|---|---|
| H1 | M1 | M1 | M1 | same model, all roles |
| H2 | M2 | M2 | M2 | same model, all roles |
| H3 | M3 | M3 | M3 | same model, all roles |
| L1 | M1 | M2 | M3 | mixed (Latin square row 1) |
| L2 | M2 | M3 | M1 | mixed (row 2) |
| L3 | M3 | M1 | M2 | mixed (row 3) |
| B0 | — | — | — | generator alone (baseline) |
| B1 | one agent, generator's own questions (current paired mode) | | | baseline |

In the three mixed line-ups each model plays each role exactly once, so with only
8 line-ups we can estimate:
- the model effect (averaged over roles);
- the role effect (averaged over models);
- the mixing effect: the mixed line-ups' average against the same-model average.

Cases: only stress settings where solo accuracy was below the top (the ladder decides
which). Settings every configuration passes can't separate anything.

## Stage 3: agents per role (the elbow), only after stages 1–2

Within the best line-up, add 1 → 2 → 3 agents to each role, using majority vote or
mean probability. Predict the curve from stage 1's error overlap, then check the
prediction against the measured runs. That check is the first test of the elbow
predictor.

## Owner choices (2026-12-09)

- Stage 2 is run twice: with the strongest and with the weakest generator on the stress
  ladder. This shows whether decision models help a weak generator more.
- The generator makes the final call (R4). A decision model as final judge is tested
  later only if stage 1 shows it is strong.
