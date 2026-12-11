# Method review: first principles, root causes, mitigations (2026-12-11)

Written at the owner's request after the model scoring run. Every number below comes from a file in
this repo; the file is named next to it. Nothing here is decided until the owner approves it
(DECISIONS.md is the record of what is decided).

## Plain-language version (for the partner)

We are building a tool that tells a developer which AI models to combine for their task without
trying every combination. For anyone to believe it, three things have to be solid: the test
questions must be fair and have one right answer, the scores must be steady enough that
re-running would give the same ranking, and the tool must be shown to work on models it has never
seen. Our checks found that the "hardest" test question so far was unfair: the answer key relied on
a rule we never told the models, and the models that refused to follow it were reasoning correctly.
That one flaw created most of the apparent gap between "strong" and "weak" models. The fix is not
just to repair that question. We need a routine that catches such flaws automatically, a proper
statistical way to measure how hard each question is, a rule for choosing models that is written
down before we see results, and comparisons that rule out "it only helped because it spent more".
Most of that can be done on this computer for free; the remaining money should go only to the
measurements that cannot be done any other way.

---

## 1. Corrections to earlier reports (open, highest priority)

**1a. The "hardest" pair was a faulty answer key, not a hard question.**
- Pair X3_split_mid-w0. The answer key says: book venue_j with a portable ramp. venue_j's text says
  "The lift is staffed until 13:30; after that the upper floor is stairs only." The event runs to 15:00.
- The solver (`pairbench/recovery/world.py`, `check_plan`, the line
  `if not covered and not ("portable_ramp" in addons and v.ramp_allowed)`) treats a ramp as
  replacing an unstaffed lift. The house rules in the case never say so, and physically a portable
  ramp cannot take a wheelchair up a floor.
- Evidence the models were right: of the 74 models perfect on the other three pairs, 58 escalated
  this case, almost all naming the lift gap or venue_k's $100 overage (runs/raw/score_2026-12-10T151653.jsonl).
- Statistical signature: item-rest correlation 0.22 for this pair, against 0.60–0.73 for the other three
  (runs/score/2026-12-10T151653/score.jsonl). A low value means doing well on the rest of the test does
  not predict doing well on this item, which is the standard flag for a faulty item.
- Scope: 3 of the 40 stress_v2 pairs have a ramp-dependent only answer (X3: 1 of 10, X4: 2 of 10).

**1b. What this changes.** On the three sound pairs, the 189 fully scored models split
0/3: 58, 1/3: 17, 2/3: 40, 3/3: 74. The "16 models got 4 of 4" result reported on 2026-12-10 was
mostly the 16 models that accepted the faulty ramp rule. The strong/weak suggestion built on it
(claude-haiku-5.5 strong, gpt-6-luna weak) should be withdrawn.

**1c. Earlier, same root cause.** The screening pair (X2_split-w6) relied on linked rooms counting
as seating before the house rules said so (fixed 2026-12-09, MODEL_SCREEN.md). That is two hidden
conventions in two runs. It is a process failure, not a one-off.

---

## 2. First principles: what must be true for the claim to hold

The claim (D1, D3): for a task type and a developer's current setup, the funnel finds the
configurations most likely to beat it, using far fewer evaluations than a full sweep, and the
recommendation holds up when tested.

| # | Must be true | Status now | Evidence |
|---|---|---|---|
| P1 | Every item has one right answer that a careful reader can derive from the text alone | **Not met** | 1a, 1c; owner's blind check (D10) not yet done |
| P2 | Items differ in difficulty in a known, measured way | **Not met** | Difficulty labels were design guesses; X4 ("top") was solved by 43%, X3 ("mid") by 13% and that was a faulty item; one pair per setting, so setting and instance are confounded |
| P3 | Scores are reliable: re-running gives the same ranking | **Unknown** | Each model answered each case once; temperature is left at provider defaults (`pairbench/harness.py` sets no temperature); no repeat runs exist |
| P4 | Configurations really differ on the task (there is something to recommend) | **Partly met** | Batch 1 and stress_v1 at ceiling for the four probe models; stress_v2 separates models, but partly through the faulty item |
| P5 | The "best configuration" from a full sweep is stable enough to be a target | **Unknown** | Never measured; needs P3 |
| P6 | The predictor has information that transfers to unseen models and tasks | **Untested** | Listing date already shows signal (avg 0.61/4 for models listed 2025 or earlier, 2.71/4 for Jul–Dec 2026), but nothing is validated on held-out models |
| P7 | Decision models add value beyond what the same spend on the generator would buy | **Untested** | No compute-matched baseline in ROLES_DESIGN.md |
| P8 | Findings carry over beyond one synthetic task | **Untested** | One task type (D6) |

---

## 3. Root causes of the problems so far

**R1. The solver knows rules the reader is not told.** Case text is rendered from the world, but
the rules the solver applies live in code (`check_plan`) and the house-rule text is written
separately by hand. Nothing checks that every rule able to change an outcome appears in the text.
Result: 1a and 1c.

**R2. Difficulty was designed from human intuition, not measured against model failure.** Batch 1
(959/960 correct) and stress_v1 (631/640 pairs) showed that what a person finds tricky (sarcasm,
slang, long threads) does not trouble current models. Separation came only when structure changed,
and some of that structure was a specification gap (R1). Hidden gaps look like difficulty because
models that guess the test-maker's convention score higher.

**R3. Screening was used as scoring.** One pair, then four, run once each, was asked to rank 189
models. With four binary items the score has five possible values, and one faulty item moved the
top tier from 74 models to 16.

**R4. Selection and measurement use the same data.** Choosing a "weak" generator because it did
badly on four pairs, then testing it on related pairs, invites regression to the mean: it would
tend to look better on retest with no help at all.

**R5. The comparison that matters most is missing.** Adding decision agents adds calls and tokens.
Without a baseline that gives the generator the same extra spend (for example, sampling it several
times and taking a vote, or having it check its own answer), any gain cannot be credited to
decision models.

**R6. Budget pressure pushed design choices.** Money now remaining: 3.867 (key check, 2026-12-10).
About 5.95 was lost to a runner crash (ERROR_LOG.md, 2026-12-09) and much of the rest went to
probes at ceiling. The fix is to do as much as possible offline and spend only on data that
cannot be obtained another way.

---

## 4. The critiques an expert reviewer would raise, and the answer to each

### Measurement validity
- **"Your hard items are just ambiguous."** Answer: a rule-coverage test in code (M1), the owner's
  blind check per setting (D10), and an automatic flag for items where stronger models do worse
  (low or negative item-rest correlation, or a negative discrimination parameter, M3). A flagged
  item is judged by a person, never dropped just because models fail it.
- **"Format-following is counted as reasoning."** Invalid replies and replies cut off at the token
  cap currently count as wrong (13 cut-offs on X4). Report them as separate outcomes, and
  give results with and without them.
- **"Escalating everything scores 50%."** Already handled: the matched-pair score credits a pair only
  when both twins are right (D5). This is a strength to state.

### Reliability and statistics
- **"Four items cannot rank 189 models."** Agreed. Fit an item response model (M3) that estimates
  item difficulty and model ability together, with uncertainty intervals. Report rankings as
  intervals, and treat models whose intervals overlap as tied.
- **"How noisy is a single run?"** Measure it: repeat a subset of model × item runs and report the
  rate at which the same model flips its answer. Fix temperature where the provider allows it,
  and record the provider that served each call (the harness already records `provider`).
- **"Is your study big enough to detect the effect?"** Do a power calculation before the
  decision-agent experiment, using measured discordance. Example (paired McNemar, 5% two-sided,
  80% power): a 20-point gain with 30% of pairs discordant needs about 56 pairs; a 10-point gain with
  20% discordant needs about 154. stress_v2 has 40 pairs, so more must be generated (this is
  free and local).

### Selection
- **"You picked models to get the result you wanted."** The selection rule is written in
  DECISIONS.md before any run (M4). Models are chosen on calibration items and evaluated on
  held-out items.
- **"Your models are already out of date."** The answer is the design, not the pick. The product's
  claim is that it handles new models, so test exactly that: train the predictor on models listed
  before a cut-off date and evaluate it on models listed after (M6). Every run already records the
  date.
- **"Why not choose by public benchmarks?"** Public benchmarks measure other skills, are often
  vendor-reported and go stale. Use them as candidate predictor inputs and test whether they
  add accuracy over price, date and size (M7). If they predict our task poorly, that supports the
  premise that general rankings are not enough.

### Comparisons
- **"Gains come from more compute, not decision models."** Compute-matched baselines (M5).
- **"The generator's question-writing is a hidden variable."** The role quizzes (stage 1) already
  measure decision models alone on exact questions. The end-to-end run must also fix and publish
  the prompt the generator uses to ask questions and to combine answers.
- **"Same-family models share errors."** Measure error overlap (planned in stage 1) and record
  provider and family in every analysis.

### Generalization
- **"It is a toy venue-booking task."** State the claim narrowly (one task type, synthetic). Add a
  second task type that is structurally different before claiming generality, then
  developer-supplied cases (D4).

### Conflict of interest and reproducibility
- **The case designer is an Anthropic model, and Anthropic models are in the candidate pool.** A
  reviewer can fairly ask whether the cases favour them. Answers: cases come from seeded code, the
  owner's blind check validates them, and results are reported with and without Anthropic models.
- **Raw replies are git-ignored** because error bodies contain a key-management link. Publish a
  sanitized copy (key link stripped) so others can re-grade.

---

## 5. Proposed method (v2), cheapest and most decisive first

Each paid step has its own `--max-cost` cap set by the owner. No step starts without approval.

**M1. Rule-coverage test (free).** Every branch in `check_plan` that can change an outcome gets a
rule id. The renderer must emit a sentence carrying that id into the case. A unit test fails if any
rule the solver used in a case's answer has no sentence in that case. Decide the ramp question
(owner): either the ramp fixes only entrance steps (realistic, so it cannot cover a lift), or the
house rules state that it covers the lift.

**M2. Item audit before any paid run (free, plus the owner's time).** Regenerate stress_v2 under
M1. The owner blind-checks 2–3 items per setting (D10). Generate enough pairs for the power
calculation.

**M3. Calibration matrix (paid, small models only).**
- A fixed panel of models, chosen by rule, answers a fixed set of audited items.
- Fit a two-parameter item response model (difficulty plus discrimination) with confidence intervals.
- Use it to flag faulty items, measure difficulty, and place each model's ability with uncertainty.
- Repeat a subset to measure run-to-run noise.

This matrix is also the dataset for M6, so the money does double duty.

**M4. Pre-registered selection rule (free).** Written into DECISIONS.md before M3's results are seen.
Proposed defaults:
- Listed on OpenRouter within 90 days of the run date.
- Output price at or below a cap the owner sets.
- No `~` aliases.
- One model per company per tier.
- Tiers from M3 ability estimates on calibration items.
- Evaluation only on held-out items.

**M5. Decision-agent experiment with fair baselines (paid).** For each chosen generator, on held-out items:
- (a) generator alone;
- (b) generator sampled k times with a majority vote;
- (c) generator checking its own answer;
- (d) generator plus decision agents (the stage 2 Latin square).

Report cost and pair success for each, and treat (b) and (c) as the bar decision models must clear.
The primary outcome and test are fixed in advance.

**M6. Validate the funnel offline (free once M3 exists).**
- The model × item matrix acts as a logged reference sweep.
- The funnel, AgentOpt's selectors (D7) and random search each "pay" to reveal entries from it.
- Success is regret (the gap between the chosen configuration and the true best, with an interval) against evaluations spent.
- A temporal hold-out tests the transfer claim: train on models listed before a cut-off, test on models listed after.

Owner approval for simulation covers this replay.

**M7. Public benchmarks as features (free, apart from looking up current sources).** Test whether
they add predictive accuracy over metadata in M6. Never use them as the selection rule.

**M8. Second task type (later).** Required before any general claim.

### What the remaining budget can and cannot support
Remaining: 3.867. Measured unit costs from our runs: role-quiz smoke test, 18 decision-model calls for
0.0006; tencent/hy4-flash, 8 generator calls on stress_v2 for 0.006; claude-haiku-5.5, 8 calls for
0.0084 (runs/score/2026-12-10T151653/score.jsonl). Mid-priced generators cost many times more per
call. The plan therefore uses inexpensive models for M3 and M5. A full reference sweep over
expensive generators is out of reach and is replaced by the offline replay in M6. If the power
calculation asks for more pairs than the budget allows, M5 is run and labelled as a pilot, not as
a confirmatory result.

---

## 6. Decisions needed from the owner

1. **Ramp rule.** (a) The ramp fixes entrance steps only and cannot cover a lift (recommended:
   realistic, so models cannot be penalised for good sense), or (b) the house rules state that a ramp
   covers the lift.
2. **Approve M1 and M2** (free): rule-coverage test, regeneration, blind check, more pairs.
3. **Approve the selection rule in M4**, including the price cap.
4. **Split the remaining 3.867** between M3 (calibration matrix) and M5 (decision-agent experiment).
5. Whether to withdraw the 2026-12-10 tier results from MODEL_SCREEN.md now (recommended), or keep
   them with the correction note.
