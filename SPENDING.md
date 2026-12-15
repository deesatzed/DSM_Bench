# Spending log

All figures are the cost OpenRouter reported per call (`usage.cost`), summed from the raw
call files in `runs/raw/` and `runs/smoke/`. Measured, not estimated.

## By run

| Run | What | Calls | Reported cost |
|---|---|---|---|
| smoke 2026-12-08 | 3 decision models, 1 scenario pair | 6 | 0.000 |
| pilot 1 2026-12-08T080318 | solo + paired, 3 generators (prompt bug run) | 72 runs | 2.059 |
| pilot 2 2026-12-08T080915 | solo + paired, 3 generators | 144 runs | 4.014 |
| probes 2026-12-08T093943 | batch 1 single components, 4 generators solo | 960 | 5.025 |
| stress_v1 run 1 2026-12-09T083931 | stopped at the first key's $14 limit | 318 ran | 3.215 |
| roles smoke 2026-12-09T112138 | 3 decision models, 1 pair of quizzes | 18 | 0.001 |
| stress_v1 resume 2026-12-09T111811 | the 962 calls run 1 couldn't make | 962 | 8.506 |
| **Total** | | | **22.82** |

The first key reported $14.14 used when it stopped; the new key reported $8.51 used
after the resume. Both agree with the call-level sums above to within the calls still
in flight when the first key ran out.

## Why the stress_v1 resume cost 8.51

| Model | Calls | Reported cost | Prompt tokens | Reply tokens | of which hidden reasoning | Reply tokens per call |
|---|---|---|---|---|---|---|
| x-ai/grok-4.7 | 241 | 4.175 | 577,952 | 573,557 | 560,843 | 2,379 |
| google/gemini-4-hydrogen | 241 | 2.091 | 319,801 | 214,851 | 199,324 | 891 |
| z-ai/glm-5.4 | 240 | 1.311 | 284,962 | 207,744 | 189,375 | 865 |
| amazon/ergo-1.0 | 240 | 0.928 | 314,035 | 214,900 | 201,288 | 895 |

- 94% of all reply tokens were hidden reasoning ("thinking"). The visible answer is a
  short JSON object.
- grok-4.7 was 49% of the run's cost: it reasons about 2.6× as long as the others, and
  its reported prompt tokens are about 2× theirs on the same cases.
- The two largest settings (M_top 1.93, M_mid 1.07) were 35% of the run.

## Controls added

- `--max-cost X` on `scripts/run_probes.py`: the run stops once reported cost reaches X.
- Refused calls are never graded; the run stops at a key-limit refusal; `--resume`
  keeps completed calls.

## Options for the owner (not applied)

- Leave grok-4.7 out of routine screening runs; use it only to confirm.
- Screen new settings with 5 pairs instead of 10, then expand only where models differ.
- Cap reasoning (OpenRouter `reasoning.effort`). This changes what is being measured,
  so it would be a deliberate experiment setting, not a silent default.

## 2026-12-09 evening: model scoring run (score_models.py)
- Key limit 16. Usage before: 9.946. After: 16.393 (over the limit by in-flight calls).
- Recorded: smoke 0.010; scoring 0.484 (563 answered calls, 67 models complete on 4 pairs).
- Lost: about 5.95 on calls that ran after a grader crash and were never recorded (see ERROR_LOG.md).
  Fixed so a crash now cancels queued calls.
- 2026-12-10: key limit raised to 26. Third attempt reported 6.159 for 985 new calls (cap 6.0, reached on the
  last calls). Key usage 16.393 -> 22.133 (+5.740 at the time of reading; the key total lags: by 2026-12-11 it had caught up, and
  16.393 -> 22.552 = 6.159, exactly the reported per-call cost). Remaining on key: 3.867. Owner: no further top-ups.
- 2026-12-11 pilot (PILOT_RESULTS.md): run A 0.3256, run B 0.3265 (caps 0.30 each). Key: usage 23.201,
  remaining 2.799. usage_daily 0.650 matched the pilot's reported cost. Key expires 2026-12-16T16:15Z.
  Workspace weekly budget: 50, 12.49 left, resets 2026-12-14.
- 2026-12-11 later: panel finish 0.280 + 0.287 (caps 0.25 each); trial smoke 0.013; trial 0.802 (cap 0.75;
  decision-model calls 0.021, generator calls 0.782). Day total reported 2.034; key usage_daily 2.031.
  Key remaining 1.417 (expires 2026-12-16T16:15Z).
- 2026-12-12: protocol-2 smoke and checks 0.017; trial v2 0.544 (cap set 0.50 against an approved 0.55; parse
  0.289, parse retry 0.031, final 0.106, solo 0.101, decision-model 0.016). Key remaining 0.852.
- 2026-12-12: hard-pairs trial 0.777 (cap 0.70; in-flight calls overshot by 0.077). Key remaining 0.075.
- 2026-12-12 (added funds, key limit 36; D20): stage 0 0.318, stage 1 5.540, fill 0.001, stage 2 paired 1.586,
  stage 2 third solo 0.468. Total 7.913 against planned caps of 9.0. Key usage_daily 7.906; remaining 2.169.
- 2026-12-13: D21 confirmation 0.647 (cap 1.20). Key remaining 1.508 (expires 2026-12-16T16:15Z).
- 2026-12-14 (added funds; key remaining 5.497 before; D23): fresh-pair sweep 1.367 (cap 2.50), two retries of
  rate-limited calls 0.016 + 0.014. Total reported 1.397. Key remaining 4.117 (expires 2026-12-16T16:15Z).
- 2026-12-14: D24 Clef 2 smoke 0.006, trial 0.589 (cap 1.00). Key remaining 3.520.
- 2026-12-15: D27 CLINC tree: probe 0.000029, run 0.018993 (cap = balance 3.504). Key remaining 3.488.
- 2026-12-15: D28 flat call: probe + run 0.015511 (cap = balance 3.488). Key remaining 3.47.
- 2026-12-15: D29 CUAD: probe 0.000382; arm W 0.2673 (554 calls incl. retries); arm S 0.5875 (4421 calls incl. retries). Key remaining 2.634.
- 2026-12-15: D30 contamination checks: CUAD titles 0.0440, CLINC reworded 0.0156, Banking77 0.0611 (total 0.1207). Key remaining 2.497.
