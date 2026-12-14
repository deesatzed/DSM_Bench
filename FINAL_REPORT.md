# PairBench: final report (2026-12-14)

## In one paragraph

PairBench set out to build a tool that tells an AI developer, cheaply, whether some other model setup would beat
the one they use now. We built a working test bench and learned two solid things about the test task. The tool
itself, the "funnel", looked very efficient when replayed on data we already had: it picked correctly 97.4% of
the time while running about 6.5% of the tests a full comparison needs. But that replay used the same data the
funnel was built on, so it has never been tested cleanly, and whether the product works is still not proven. Total
spend was $50.64 on two API keys. About $10 of that bought nothing usable or repeated an answer we already had.

## What was built (works, checked)

- **Test cases.** Realistic event-booking cases: a message thread plus about 30 venues, with exactly one right
  answer worked out by code. Cases come as "twins" that differ by one detail which changes the right answer.
  A model gets credit only if it answers both twins right, which catches lucky guesses.
  There are 200 hard twin pairs no model was tuned on (stress_v3 80, stress_v3b 80, stress_v3c 40).
- **Runner and grader.** These run real models through OpenRouter, grade every answer and stop at a spending cap.
  Refused calls are recorded and never counted as answers. 35 of 35 automated tests pass.
- **Funnel (the recommender's core).** It chooses which setup to test next, drops weak setups early, and stops when
  it is 95% sure. It ends with "switch to X", "keep yours", or "can't tell within budget".
  The comparison methods were written from published papers.
- **Vote predictor.** It predicts, from 2 answers per case, how much a majority vote of 3 answers would help.

## What we learned (solid, measured)

1. **Decision models did not help on this task.** We ran six tests across several AI models (D18, D20, D21, D24 and
   two earlier pilots). The one promising result, 40/40 against 34/40, did not hold up on 80 new pairs: the paired
   setup got 69/80 and the model alone got 70/80. Cloudflare's Clef 2 got 34/40, liquid 36/40 and the model alone
   38/40, and Clef 2's decision step cost 6 times liquid's.
2. **A majority vote of 3 answers did help, every time we measured it.** It scored 74/80 against 70/80, and 40/40
   against 38/40. In each test it was also cheaper than adding a decision model.
3. **One run can mislead.** When 16 models each answered the same 80 pairs twice, mid-ranked models changed
   their result on 9 to 14 of 76 pairs between the two runs. Seven models were nearly tied at the top, at costs
   from $0.187 to $0.505 for the same work. This is the problem the tool was meant to solve: picking a model from
   one quick test often picks wrong.
4. **The new DeepSeek release (1214) matched the old one (1017) on every pair both answered.** It was 10% cheaper
   per answer, but its provider refused 43 of 240 calls because of rate limits.

## What is not proven

- **The funnel on new data.** Its results so far come from replaying the one full comparison we have. The funnel's
  settings were fixed before the replay, which helps, but a clean test needs a second full comparison.
  The last one cost $5.86.
- **Anything beyond venue booking.** All results come from one kind of task.
- **The vote predictor.** It passed one test on fresh data, but only two of the four models made any mistakes,
  so only those two really tested it.
- **Whether developers want this.** We never examined it.

## Where the money went (measured, OpenRouter's per-call costs)

| Phase | Dates | Spent | What it bought |
|---|---|---|---|
| Building and difficulty probes | Dec 8–9 | $22.82 | Cases, runner, grader. Includes a $2.06 run spoiled by a prompt bug. One expensive model, grok-4.7, took $4.18 of a single run. |
| Screening about 190 models | Dec 9–10 | $12.60 | The model list used later. $5.95 was lost: calls kept running after a crash and were never recorded. |
| Pilots and trials | Dec 11–12 | $3.37 | Fixed the paired setup; first decision-model tests. |
| Full comparison of 16 models | Dec 12 | $7.91 | The data behind findings 1–3 and the funnel replay. The most useful spend. |
| Follow-up tests | Dec 13–14 | $2.64 | Confirmed again that decision models don't help ($1.24); vote-predictor and DeepSeek test ($1.40). |
| Not matched to a run | | $1.29 | Calls still running when a spending cap was reached. |
| **Total** | | **$50.64** | First key $14.14 (used up); current key $36.50 used, $3.52 left, expires 2026-12-16. |

**Spend that bought nothing or repeated a known answer, about $10:**

| Item | Spent |
|---|---|
| The crash loss | $5.95 |
| The prompt-bug run | $2.06 |
| Repeat decision-model tests after two negative results | $1.24 |

I also put the clean funnel test behind side questions. It should have come first.

## Is it feasible?

- **Technically, probably.** The replay result is strong. The first version found a top model 99–100% of the
  time using about one test in seven, half what the best method from published papers needed. The second version
  answered "switch or keep" correctly 97.4% of the time using about one test in fifteen.
  Findings 2 and 3 show the need is real.
- **Proven, no.** A single clean test would settle it, with pass or fail rules written down before it runs.

## Update after the free public-data test (D25, same day)

The funnel was tested on public HELM results (70 models, 3 benchmarks), with pass rules written first. It
failed: 12-20% wrong answers. It works with 16 options but becomes overconfident with 70. A paired version
halved the errors but passed on only 1 of 3 benchmarks. No money was spent on this test.

## Final outcome (D26, same day): project stopped

One last free attempt added a correction for comparing many options and was tested on public data never used
before (HELM lite: 95 models; MMLU, MedQA, commonsense). It was almost never wrong (0.0-0.3%) but answered
"can't tell" too often (7-61%), and it passed none of the three tasks. By the rule agreed in advance, the
project stops here. Both public-data tests together cost nothing.

**Bottom line:** the recommender's efficiency looked strong with 16 options and does not hold up with 70-95.
What remains useful: the test bench, the twin-pair cases, the finding that a majority vote of 3 answers beat
every decision-model setup we tried, and a public-data replay harness (scripts/replay_d25.py, replay_d26.py)
that can test any future selection method for free.

## Options (before the public-data test)

1. **Stop here.** The bench, the cases and these findings are saved and documented in the repository.
2. **Run one decisive test, then stop or continue.** Do one fresh full comparison and judge the funnel against
   rules fixed in advance. If it fails, the project ends with a clear "no". The current $3.52 is not enough;
   the last such run cost $5.86.

## Where things are

- Every decision and its result, written before each run: `DECISIONS.md`.
- Full results: `PILOT_RESULTS.md`, `FUNNEL_REPLAY.md`.
- Spending: `SPENDING.md`.
- Errors and fixes: `ERROR_LOG.md`.
- Progress and checklist: `PROGRESS.md`.
- Code: https://github.com/deesatzed/DSM_Bench (public). The last four local commits are not pushed yet.
