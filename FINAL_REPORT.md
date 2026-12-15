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

## Redirect after the stop (2026-12-14 to 12-15): cheap decision models on real public tasks

**Plain version for the partner.** After the recommender was stopped, we tested a simpler idea on real, public,
human-labelled data. A very cheap "decision model" answers short multiple-choice or yes/no questions about a piece
of text. On two real tasks it clearly beat the free, standard method, for a small fraction of a cent per item:
- sorting customer requests, including spotting requests that fit no category;
- spotting contract clauses that lawyers flag for review.
Splitting the work into steps (a decision tree) or into pieces did not make it more accurate, and it cost more.
So the value is in the cheap model reading text against clear definitions, not in the tree structure.

**What was tested** (all with liquid/d1.3-ultra, owner's pick; data licenses checked at source; DATASETS.md)

| Task | Data | Free classifier (this machine) | Decision model | Cost per item (measured) |
|---|---|---|---|---|
| Route requests to 150 types, or "none of these" | CLINC150, 550 test requests | 90.4% right; 16% of "none" caught | one call: 96.7% right; 82% caught. Tree (2–3 calls): 96.4%; 76% | $0.000028 (one call) |
| Flag 33 kinds of contract clause | CUAD, 501 contracts, attorney labels | median score 0.870 | median score 0.973; better on 33 of 33 flags | $0.00053 per contract |

The score is ROC AUC: how well a method ranks flagged contracts above unflagged ones. 0.5 is guessing; 1 is perfect.

**What did not help**
- **The tree on routing:** 510 of 550 right, against 517 for one flat call (p = 0.265). It was slower
  (0.29 s against 0.16 s per request) and dearer.
- **Splitting contracts into parts:** the same accuracy (p = 0.296) at twice the cost. It is only needed for the
  9 contracts longer than the model's input limit.
- **A tree learned from perfect answers on our own venue task:** 94.6% of cases right, while exact code gets 100%
  (`scripts/oracle_tree.py`).

**Caveats (not tested)**
- Both datasets have been public for years, so the model may have seen them in training. A check on fresh or
  private data is the next thing to do before relying on these numbers.
- Only one decision model was tried. There were only 100 "none of these" requests, so that figure is loose:
  76% has a 95% range of 67–83%.
- These are ranking scores and accuracies on public benchmarks, not results on the owner's own documents.
  Sensitive documents would need approval before being sent to a hosted model.

**Spend for the redirect** (measured per call): CLINC tree $0.019, flat call $0.016, CUAD $0.855; about $0.89 in
all. The key balance fell from $3.504 to $2.634. Project total is now about $51.53 (earlier $50.64 plus $0.89).
Details: DECISIONS.md D27–D29; graphs in `runs/clinc_tree/2026-12-15T065111/graph.png` and
`runs/cuad/2026-12-15T093253_W/graph.png`.

**Possible uses, if the contamination check holds up:** triage of incoming requests, with "none of these" sent to
a person; first-pass flagging of documents for expert review; both at well under a tenth of a cent per item.

## Contamination checks (D30, 2026-12-15, $0.121 measured)

| Check | Result | Reading |
|---|---|---|
| CUAD: model shown only the contract title | median AUC 0.707, against 0.692 for a free classifier on titles (p = 0.163), and 0.973 with full text | No sign the model knows the labels without reading |
| CLINC: same 550 requests, reworded by fixed code | 521 right, against 517 on the exact text (p = 0.344) | No sign of memorised exact wording (mild rewording, weak test) |
| Banking77: a second routing set, never used before | 91.8% right, against 89.4% for the free classifier; 3,078 queries; p < 0.0001 | The model wins again, by a smaller margin |

## Independent review of the redirect (D27–D30): holes, and what each one means

Written as a skeptical outside reviewer. Severity: **Critical** would change the conclusion; **Major** limits it;
**Minor** is worth noting.

| # | Hole | Severity | Status |
|---|---|---|---|
| 1 | **The baseline is weak.** The "free classifier" is TF-IDF + logistic regression, a basic method. Stronger free methods (sentence embeddings, small fine-tuned models) exist and were not run, so "beats the free method" means beating a basic one. | Major | Open. Cheap to close: free, on this machine. |
| 2 | **No cheap chat model was compared.** A general chat model at a similar price might do as well as the decision model. "Use decision models" is not shown against that alternative. | Major | Open (small paid run). |
| 3 | **One decision model.** Every result is liquid/d1.3-ultra. Others may be better or worse. | Major | Open. |
| 4 | **The tree idea was tested only in simple shapes:** a 2-level label tree, cutting text into parts, and a tree learned from perfect answers. The owner's fuller design was never tested: forks that read different evidence, with critical-thinking templates per node. "Trees add nothing" holds only for these shapes. | Major | Stated as a limit. |
| 5 | **Contamination is only checked indirectly.** The title-only and rewording checks found nothing, but neither can rule memory out. All three datasets are public. | Major | Partly mitigated. Only fresh data would settle it. |
| 6 | **For contracts, AUC (a ranking score) is not a working setting.** How many clauses would be missed, and how many false alarms raised, at a usable cut-off was not measured. | Minor | Open (free, from saved answers). |
| 7 | **Sample sizes.** Only 100 "none of these" requests (the 76% catch rate has a 95% range of 67–83%); CLINC used 550 of 5,500 test requests. | Minor | Stated with intervals. |
| 8 | **Rate limits.** At 8 calls side by side, 12% of the split arm's calls were turned away at first. All succeeded on retry, but throughput is limited. | Minor | Recorded. |
| 9 | **Cost bookkeeping.** Per-call measured costs and the key-balance drop differ slightly (the balance updates with a lag). | Minor | Both reported. |
| 10 | **Fairness to the free classifier.** It was trained on each dataset's training split. The decision model was not trained at all, and only saw label names and definitions. This favours the free classifier, so it is not a hole in the model's favour. | — | Noted. |

**What the review does not find:** prompts were mechanical, built from label names and CUAD's own definitions.
Each plan was written down before any spend. Labels were checked: CUAD's two label formats agree on 16,564 of
16,566. Every paid result is paired against its comparison on the same items.

## Conclusions (2026-12-15)

**Established on real public data, measured:**
1. A cheap decision model, used zero-shot with label names or attorney definitions as the options, beat a basic
   trained text classifier on all three tasks:
   - routing CLINC150: 96.7% against 90.4%, with 82% of "none of these" caught against 16%;
   - routing Banking77: 91.8% against 89.4%;
   - flagging all 33 CUAD clause types: median AUC 0.973 against 0.870.
2. It is very cheap and fast: about $0.00003 per request and $0.0005 per contract, with a median 0.16 s per request.
3. Splitting the work into a tree or into parts did not add accuracy on these tasks, and cost more. One question
   with all the options was best.
4. The contamination checks found no sign of memory, though they cannot rule it out.

**Not established:** advantage over stronger free methods or over cheap chat models (holes 1–2); other decision
models (3); the fuller tree design (4); performance on the owner's own documents.

**Recommendation.** The useful finding is narrow and practical: for sorting text into known categories, or
flagging known clause types, a decision model is a strong, very cheap first pass. If this is taken further:
- the next steps are the free stronger-baseline check (hole 1) and a small cheap-chat-model comparison (hole 2),
  before any claim that decision models are the best choice;
- then a pilot on the owner's own non-sensitive documents.
The original recommender (PairBench) remains stopped. No further spending is planned without a new written plan.

**Spend for the redirect, measured per call:** D27 $0.019, D28 $0.016, D29 $0.855, D30 $0.121, about $1.01 in all.
The key went from $3.504 to $2.497. The project total is about $51.65 ($50.64 + $1.01).

## Update after the review's free checks (2026-12-15, no spending)

Hole 1 (weak baseline) was tested with a stronger free method: sentence embeddings + logistic regression
(DATASETS.md, "Free checks 2"). It **changes the conclusion for short-text routing:**
- **Banking77:** the free embedding classifier beat the decision model: 93.8% against 91.8% (p < 0.0001).
- **CLINC150:** the decision model is still better overall (517 against 472 of 550 right, p < 0.0001), mostly
  because it catches "none of these" requests (82% against 42%). With a cut-off, the free method comes close.
- **CUAD contracts:** the decision model stays far ahead (median AUC 0.973 against 0.804 for embeddings and
  0.870 for TF-IDF). In practice, to catch 95% of flagged clauses, the decision model raises false alarms on
  14.8% of unflagged clauses, against 48.9% for the free classifier. At its natural setting it misses 15.0% of
  flagged clauses, with 4.1% false alarms.

**Revised conclusion.** The decision model's clear, measured advantage is in **reading long documents against
written definitions** (contract flags) and in **recognising requests that fit no category**. For routing short
messages into known categories with plenty of labelled examples, a free embedding classifier trained on those
examples does as well or better, at no per-call cost. Holes 2–4 (cheap chat model, other decision models, the fuller
tree design) remain open.
