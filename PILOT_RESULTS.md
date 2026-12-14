# Pilot on stress_v3 (2026-12-11)

Design (D15, D16): the 16-model panel chosen by rule (runs/panel_D15_2026-12-11.txt) answers 20 pairs
(5 per setting, w0–w4) of cases/stress_v3, solo, run twice (pilotA, pilotB), each run capped at 0.30.
Results: runs/score/2026-12-11T082543_pilotA, runs/score/2026-12-11T083512_pilotB.
Analysis: `python3 scripts/analyze_pilot.py <A>/score.jsonl <B>/score.jsonl`.

## Coverage (open)
Both runs reached the cap. Models run cheapest first, so 9 models were graded on all 20 pairs and
inclusionai/lingsante-3.1-air-vl on 6. Six were not reached: nvidia/nemotron-3.5-super-vl,
particle-ai/particle-1, anthropic/claude-haiku-5.5, meta/muse-ember, openai/gpt-6-luna,
ricursiveai/ripple-65b-preview. Reported cost: A 0.3256, B 0.3265. All calls HTTP 200.

## Results (run A; run B in brackets)
| Model | Pairs right of 20 | 95% interval (A) | Cost A |
|---|---|---|---|
| thinkingmachines/inkling-2-mini | 20 (20) | 0.84–1.00 | 0.0670 |
| deepseek/deepseek-v4.1-flash-1017 | 20 (19) | 0.84–1.00 | 0.0527 |
| qwen/qwen4-35b-a3b | 19 (17) | 0.76–0.99 | 0.0334 |
| xiaomi/mimo-v2.6-flash | 19 (19) | 0.76–0.99 | 0.0395 |
| tencent/hy4-flash | 18 (18) | 0.70–0.97 | 0.0238 |
| minimax/minimax-m3.1-flash | 15 (15) | 0.53–0.89 | 0.0672 |
| prism-ml/ternary-bonsai-2-9b | 9 (8) | 0.26–0.66 | 0.0264 |
| scaledown/summarize | 3 (2) | 0.05–0.36 | 0.0048 |
| upstage/solar-mini-4-5 | 3 (2) | 0.05–0.36 | 0.0013 |

## Findings
1. **Run-to-run noise is real.** Between run A and run B the pair result changed in 26 of 184
   (model, pair) results, and the single-case outcome in 56 of 368. Totals moved by at most 2 pairs
   (qwen4-35b-a3b, lingsante); top models were the most stable. A single run is not enough to call
   a small difference between configurations.
2. **The designed difficulty order now holds.** Solves summed over the 9 fully graded models
   (45 per setting): Y1_addons 37, Y2_split 35, Y3_split_mid 30, Y4_split_top 24. Under v2 the
   "mid" setting looked hardest because of the faulty ramp item.
3. **No faulty-item signal.** Lowest item-rest correlation 0.22 (Y3_split_mid-w1), not under the
   0.2 flag line; others 0.55–0.94. With only 9 models this check is weak. The owner's blind check
   still stands.
4. **Headroom.** The top five cheap models score 18–20 of 20 alone, so decision agents can only
   show a gain with weaker generators: minimax-m3.1-flash (15) and ternary-bonsai-2-9b (9) in this panel.

## Panel finish runs (2026-12-11, pilotA2 / pilotB2)
Resumed both runs for the models not reached, cap 0.25 each. Reported cost 0.280 and 0.287 (0.567 against
the 0.50 promised; in-flight calls finish after the cap). 13 of 16 models now graded on all 20 pairs in both
runs. meta/muse-ember partial. openai/gpt-6-luna and ricursiveai/ripple-65b-preview still not reached.
New: nvidia/nemotron-3.5-super-vl 20 (19), particle-ai/particle-1 20 (20), inclusionai/lingsante-3.1-air-vl
17 (16), anthropic/claude-haiku-5.5 16 (15). Run-to-run, 13 models: pair result differs in 35 of 273.
Lowest item-rest correlation 0.29; no item flagged.

## Decision-model pilot trial (2026-12-11, runs/trial/2026-12-11T140027_pilot)
Design in scripts/run_trial.py docstring, fixed before running. Generators minimax/minimax-m3.1-flash and
prism-ml/ternary-bonsai-2-9b; held-out pairs w5–w9 of each v3 setting (20 pairs); arms: solo, vote3 (majority
of 3 solo answers, more generator calls than a paired run), and paired with each decision model in .env.
Cap 0.75; reported cost 0.802 (decision-model calls 0.0206 of it, generator calls 0.7817). The cap stopped the
run early, so arms have 13–16 pairs graded.

Pairs right on pairs graded for both the arm and solo (arm-only wins / solo-only wins, exact McNemar p):
| Generator | solo | vote3 | gemini-decision-1 | liquid d1.3-ultra | microsoft-decision-1.1 |
|---|---|---|---|---|---|
| minimax-m3.1-flash | 12/16 | 16/16 (4/0, p 0.125) | 10/15 (1/3) | 7/16 (1/6) | 9/15 (1/4) |
| ternary-bonsai-2-9b | 6/15 | 5/15 (0/1) | 2/15 (0/4) | 4/14 (1/3) | 1/13 (0/4) |

**Why the paired arms lost: mostly our protocol, not the decision models.**
- The generator's question-writing step failed in 30 of minimax's paired cases and 27 of bonsai's.
- Minimax: 26 of its failures were cut off at the provisional 16,000-token cap. The prompt
  (PARSE_SYSTEM) asks the generator to copy every record into `state` for the decision model, and on large
  cases that output does not fit. Median output of this step was 7,225 tokens.
- Bonsai: malformed questions (invalid JSON 12, no questions 7, a choice with fewer than 2 options 6, others 2).
- 3 decision calls were refused (HTTP 422) for score questions with 1 or 12 levels. Our validator does not
  check the API's 2–10 level rule.
- Where the paired run did reach the final call, single cases right were: minimax 64 paired against 60 solo
  on the same cases; bonsai 37 paired against 42 solo. Those cases are not a fair sample (shorter cases get
  through), so this is not evidence either way.

**Conclusion.** The pairing idea has not had a fair test yet. Majority vote of 3 lifted the mid generator
(16/16 against 12/16; not significant at this size). Decision-model calls cost little (0.02 of 0.80); the
cost is the generator writing questions and state.

## Trial v2: paired protocol 2 (D17), 2026-12-12

Run: `runs/trial/2026-12-12T073739_v2/`. Unseen pairs w10–w14 of each stress_v3 setting; generators minimax-m3.1-flash
and ternary-bonsai-2-9b; arms solo, vote3, and one paired arm per decision model. Cap 0.50 reached at reported
cost 0.502; calls in flight brought it to 0.544. Graded: 12 of 20 pairs (Y1 w10–w14, Y2 w10–w14, Y3 w10–w11).
The job list runs pairs in order, so the hardest settings (rest of Y3, all of Y4) were never reached.

| Generator | solo | vote3 | gemini | liquid | microsoft |
|---|---|---|---|---|---|
| minimax-m3.1-flash | 12/12 | 12/12 | 11/11 | 12/12 | 12/12 |
| ternary-bonsai-2-9b | 4/11 | 6/11 (2/0, p 0.50) | 5/11 (3/2, p 1.0) | 5/11 (3/2, p 1.0) | 6/11 (5/3, p 0.73) |

(Pairs right, on pairs graded for both the arm and solo; in brackets, pairs only the arm got right / only solo got
right, exact McNemar p.)

**What the fix changed.** Question-step failures fell from 57 to 4 (bonsai: 3 liquid, 1 gemini; minimax 0). One
question call of 160 hit the token cap. Retries were needed in 7 of 71 minimax and 13 of 68 bonsai paired runs.

**What it shows.** Nothing yet about whether pairing helps. Minimax solo was already perfect on these pairs, so there
was no room to gain. Bonsai's paired arms were 1–2 pairs above solo, well within chance at 11 pairs.

**Cost.** Decision-model calls 0.016 of 0.544. Generator question-writing (0.320 with retries) is the main cost of a
paired arm, about 4–5 times a solo answer for minimax.

**Open concern.** Minimax's questions name the venue it already favours ("Is venue_av within 3.0 km…"). The decision
model may then be checking the generator's pick rather than judging independently.

## Trial on hard pairs (D18), 2026-12-12

Run: `runs/trial/2026-12-12T123443_hard/`. Generators chosen by the D18 rule: minimax-m3.1-flash and
claude-haiku-5.5. Decision model liquid/d1.3-ultra only. Pairs Y4 w10–w19 then Y3 w12–w19, hardest first.
Cap 0.70 reached at 0.703; calls in flight brought it to 0.777. Graded: 12 of 18 pairs (all ten Y4, Y3 w12–w13).

| Generator | solo | vote3 | paired with liquid |
|---|---|---|---|
| claude-haiku-5.5 | 12/12 | 11/11 (0/0) | 9/11 (0/2, p 0.50) |
| minimax-m3.1-flash | 9/12 | 9/12 (1/1) | 8/12 (1/2, p 1.0) |

**Findings.**
- The decision model did not help either generator. It made haiku worse on 2 pairs (one breach, one needless
  escalation) and gained minimax 1 pair while losing 2. Small numbers; not significant.
- Haiku solved all 12 hard pairs alone, though it solved 13 of 20 hard pair results in the pilot. The D18
  rule chose it on pilot numbers that did not hold up, the same run-to-run noise seen in the pilot.
- Minimax's failures on hard pairs are mostly our token cap, not wrong reasoning: 10 of its answers stopped at
  the provisional 16,000-token limit (7 solo, 1 question retry, 2 final calls), all on escalate twins. It
  chose minimax as "right about half the time" partly because of that cap.
- Leading questions (trial v2 logs): every minimax question set names venues, but only 2 of 72 name a single
  venue (bonsai 4 of 64). Questions that point at one answer are rare.

## Reference sweep, stage 1 (D20), 2026-12-12

Runs: `runs/sweep/2026-12-12T200401_s0` (check), `..._s1` (sweep, resumed from s0), `..._s1fill` (5 calls to
scaledown/summarize refused with HTTP 429 upstream rate limit, retried; this folder holds the complete set).
16 D15 panel models x 80 stress_v3 pairs x 2 cases x 2 independent samples = 5,120 answers, all graded.
Token cap 32,768: 4 answers hit it (inkling 3, minimax 1). Reported cost 5.859 (s0 0.318, s1 5.540, fill 0.001);
key usage_daily 5.858.

Pairs right of 76 (pairs graded for every model in both samples before the fill), by sample, and solves by
setting summed over both samples (Y1 of 40, Y2 38, Y3 38, Y4 36):

| Model | s0 | s1 | Y1 | Y2 | Y3 | Y4 | flips | cost |
|---|---|---|---|---|---|---|---|---|
| meta/muse-ember | 76 | 76 | 40 | 38 | 38 | 36 | 0 | 0.505 |
| deepseek/deepseek-v4.1-flash-1017 | 76 | 75 | 40 | 38 | 37 | 36 | 1 | 0.280 |
| particle-ai/particle-1 | 74 | 74 | 40 | 38 | 36 | 34 | 2 | 0.346 |
| thinkingmachines/inkling-2-mini | 74 | 72 | 40 | 38 | 35 | 33 | 4 | 0.472 |
| tencent/hy4-flash | 73 | 74 | 40 | 38 | 35 | 34 | 3 | 0.187 |
| anthropic/claude-haiku-5.5 | 73 | 73 | 40 | 38 | 38 | 30 | 2 | 0.357 |
| qwen/qwen4-35b-a3b | 72 | 74 | 39 | 38 | 38 | 31 | 4 | 0.248 |
| ricursiveai/ripple-65b-preview | 71 | 69 | 40 | 36 | 36 | 28 | 12 | 0.962 |
| xiaomi/mimo-v2.6-flash | 69 | 73 | 39 | 37 | 35 | 31 | 10 | 0.299 |
| openai/gpt-6-luna | 68 | 69 | 39 | 36 | 35 | 27 | 9 | 0.161 |
| minimax/minimax-m3.1-flash | 67 | 69 | 40 | 37 | 36 | 23 | 10 | 0.495 |
| nvidia/nemotron-3.5-super-vl | 65 | 67 | 36 | 38 | 31 | 27 | 14 | 0.764 |
| inclusionai/lingsante-3.1-air-vl | 63 | 63 | 38 | 38 | 31 | 19 | 10 | 0.496 |
| prism-ml/ternary-bonsai-2-9b | 27 | 29 | 31 | 19 | 4 | 2 | 18 | 0.237 |
| scaledown/summarize | 8 | 7 | 7 | 6 | 2 | 0 | 7 | 0.037 |
| upstage/solar-mini-4-5 | 5 | 4 | 4 | 5 | 0 | 0 | 5 | 0.011 |

(flips = pairs whose result differed between the two samples, of 76.)

**Findings.**
- Difficulty order holds for the field: Y1 > Y2 > Y3 > Y4.
- The top is crowded: 7 models within 4 pairs of each other. Cost differs about 2.7 times among them
  (hy4-flash 0.187, muse-ember 0.505). This is the case a recommender has to settle cheaply.
- Run-to-run flips range from 0 (muse-ember) to 18 (bonsai). Mid-ranked models flip on 9-14 of 76 pairs,
  so a single run cannot separate them.
- D20 stage 2 rule picks gpt-6-luna (hard success 0.84), minimax-m3.1-flash (0.80), lingsante-3.1-air-vl (0.68).

## Reference sweep, stage 2: decision-model test (D20), 2026-12-12

Runs: paired `runs/trial/2026-12-12T214157_s2paired/` (240 jobs, all ran, 1.586); third solo sample
`runs/raw/sweep_*_s2vote.jsonl` (240 calls, none refused, 0.468). Generators by the D20 rule: gpt-6-luna,
minimax-m3.1-flash, lingsante-3.1-air-vl. Pairs: all 40 Y3 + Y4 pairs. Decision model liquid/d1.3-ultra.
Solo = sweep sample 0; solo1 = sample 1; vote3 = majority of samples 0-2.

Pairs right of 40 (arm-only / solo-only discordant pairs, exact McNemar p against solo):

| Generator | solo | solo1 | vote3 | paired with liquid |
|---|---|---|---|---|
| gpt-6-luna | 34 | 34 (3/3) | 38 (4/0, p 0.125) | 40 (6/0, p 0.031) |
| minimax-m3.1-flash | 31 | 32 (6/5) | 35 (5/1, p 0.22) | 34 (5/2, p 0.45) |
| lingsante-3.1-air-vl | 27 | 26 (4/5) | 31 (4/0, p 0.125) | 24 of 39 (7/10, p 0.63) |

Paired against vote3 (the same-spend baseline): luna 2/0 (p 0.50), minimax 1/2 (p 1.0), lingsante 5/12 (p 0.14).
Cost on these 80 cases: luna solo 0.061, vote3 0.181, paired 0.214; minimax 0.182, 0.608, 0.773;
lingsante 0.181, 0.559, 0.597. lingsante's question step failed in 7 paired runs.

**What this shows.**
- First positive signal for a decision model: luna with liquid got all 40 hard pairs, against 34 alone, and it never
  lost a pair solo got. The two solo samples differ on 6 pairs (3/3), so 6/0 is more than run-to-run noise.
- It is not conclusive. Six arm-vs-solo tests were run; with that many, p 0.031 does not clear a corrected
  threshold (0.05/6 = 0.008). It needs a confirmation on new items before it is claimed.
- Asking the same generator three times and taking the majority did nearly as well at slightly lower cost
  (luna 38/40 for 0.181 against 40/40 for 0.214). Against that baseline the decision model is not shown to add value.
- For minimax the decision model made no difference; for lingsante it hurt, partly through failed question sets.
- So the gain, if real, depends on the generator. That is the kind of result the recommender is meant to predict.

## Confirmation test D21: gpt-6-luna with liquid on 80 new hard pairs, 2026-12-13

Run: `runs/trial/2026-12-13T121136_confirm/`. cases/stress_v3b (40 Y3 + 40 Y4, never used before). All 640 jobs
ran; reported cost 0.647 (cap 1.20).

| Arm | Pairs right of 80 | vs solo (arm-only / solo-only) | p | cost |
|---|---|---|---|---|
| solo | 70 | | | 0.122 |
| vote3 | 74 | 4 / 0 | 0.125 | 0.233 |
| paired with liquid | 69 | 6 / 7 | 1.000 | 0.414 |

Paired against vote3: 3 / 8, p 0.23. Question-writing retries: 1 of 160.

**Outcome of the pre-registered test: not confirmed.** Paired was not ahead of solo (69 against 70). The stage 2
result (40/40 against 34/40) did not repeat on new items; it was most likely chance among six comparisons.
The decision model changed which pairs luna got right (13 discordant) without improving the total, and it cost
3.4 times solo. Majority of three solo answers was again the best arm (74/80), at 1.9 times solo, but that is
also not significant (p 0.125).

## D23: fresh 40 hard pairs (stress_v3c), 3 samples, 2026-12-14

Runs: `runs/sweep/2026-12-14T083131_d23` plus retries `..._d23fill`, `..._d23fill2` (complete set). Report:
`runs/d23_report.txt`. 4 models x 40 pairs x 2 cases x 3 samples = 960 jobs; 917 graded; 43 deepseek 1214
calls refused by upstream rate limits (ERROR_LOG.md). Cost 1.397.

| Model | s0 | s1 | s2 | cost per answer | mean output tokens |
|---|---|---|---|---|---|
| minimax-m3.1-flash | 33/40 | 31/40 | 30/40 | 0.002668 | 4005 |
| deepseek-v4.1-flash-1017 | 40/40 | 40/40 | 40/40 | 0.000861 | 3648 |
| mimo-v2.6-flash | 36/40 | 37/40 | 39/40 | 0.001655 | 2174 |
| deepseek-v4.1-flash-1214 | 27/27 | 39/39 | 18/18 | 0.000778 | 1993 |

**DeepSeek 1214 against 1017.** Same result on every pair both answered (27, 39 and 18 pairs by sample; no
pair differed). 1214 used about half the output tokens and cost 10% less per answer, measured. These cases do
not separate the two: 1017 was already perfect. (Earlier draft said cloudflare/clef-2 is not in the catalog: wrong, see D24.)

**Majority-of-3 predictor v2: passed the pre-registered test** (inside the 95% interval for 4 of 4 models).
Weak evidence: the two DeepSeek models were perfect, so only minimax (predicted 0.803, measured 0.800, solo
0.800) and mimo (predicted 0.990, measured 1.000, solo 0.912) test anything. v1 was off by +0.014 and -0.022.

## D24: Clef 2 as a decision model, 2026-12-14

Run: `runs/trial/2026-12-14T091550_d24/` (report `runs/d24_report.txt`). gpt-6-luna on the 40 fresh pairs
(stress_v3c); 400 jobs, every call HTTP 200; 1 question-writing retry in 160 paired runs. Cost 0.589 (+0.006 smoke).

| Arm | Pairs right | vs solo (arm-only / solo-only) | p | Cost |
|---|---|---|---|---|
| solo | 38/40 | | | 0.062 |
| majority of 3 | 40/40 | 2 / 0 | 0.500 | 0.120 |
| luna + liquid | 36/40 | 2 / 4 | 0.688 | 0.209 |
| luna + Clef 2 | 34/40 | 2 / 6 | 0.289 | 0.260 |

Clef 2 against liquid: 2 pairs only Clef 2 got, 4 only liquid got (p 0.688). Clef 2's decision step cost 6.0x
liquid's (0.001113 against 0.000186 per case). Clef 2 is not better on this task; neither decision model beat
solo, matching D21. Its 4 "avoidable breach" errors (booked a plan that broke a rule when a valid one existed)
are the most of any arm.
