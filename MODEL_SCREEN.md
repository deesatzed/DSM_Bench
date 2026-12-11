# Model screening unit test (2026-12-09)

Owner request: test the models at openrouter.ai/models?output_modalities=text&max_price=5.
Script: scripts/screen_models.py. Results: runs/screen/2026-12-09T115010/screen.jsonl. Model list snapshot:
runs/screen/models_2026-12-09.json.

Set: 236 text models with input and output price at most $5 per million tokens (variants
with ':' such as :batch, :tee, :free, and openrouter/* routers left out). Models whose id
starts with '~' are moving "latest" aliases and duplicate a named model.

Test: one matched pair from stress_v2 (X2_split-w6), solo, 2 calls per model. The workable
case needs a linked second room (room_link); its twin's second room is too small.
- U1 reachable (both calls HTTP 200): 217 pass, 19 fail (rate limits, provider policy
  blocks, models that refuse multi-turn or require special formats)
- U2 valid answer format: 14 more fail
- U3 not cut off at the 16,000-token cap: 2 more fail
- Pass all three: 203. Pair answered correctly: 66.
- Reported cost: 1.439 for all 472 calls.

Of the 137 models that passed but got the pair wrong, 71 escalated the workable case
(most missed or ignored the linked room; 9 objected to splitting the audience) and 26
booked a venue that broke a commitment in both cases.

Caveat: one pair per model. A right answer here is a single observation, not a score.
Design fix made after this run: the house rules now say two linked rooms count as
seating everyone in them (9 models' escalations were arguably reasonable without it).

## Scoring on 4 more pairs (runs/score/2026-12-10T151653)
Pairs: X1_addons-w0, X2_split-w0, X3_split_mid-w0, X4_split_top-w0 (one per harder setting), solo,
194 screened models ("~" aliases skipped). Done in three attempts (crash and key limit, see ERROR_LOG.md).
189 models graded on all 4 pairs; 3 partial (tencent/hy-mt2-7b, qwen/qwen3-vl-235b-a22b-instruct,
openai/gpt-6.1-terra-pro); 2 never graded (z-ai/glm-4.6v, qwen/qwen2.5-vl-72b-instruct). The $6 cap was
reached on the last calls. 19 calls refused (429) in the final attempt, not graded.

Pairs right out of 4 (189 models): 0: 56, 1: 17, 2: 38, 3: 62, 4: 16.
Per pair, correct of graded: X1_addons 118/191, X2_split 121/192, X3_split_mid 24/189, X4_split_top 82/189
(13 cut off on X4).

4 of 4, cost for all 8 calls: tencent/hy4-flash 0.0060, anthropic/claude-haiku-5.5 0.0084,
z-ai/glm-5.3-flash 0.0118, thinkingmachines/inkling-2-mini 0.0125, meta/muse-ember 0.0197,
reflection/beam-1.0-501b-a23b 0.0523, minimax/minimax-m4 0.0563, radixark/daisyrose-27b 0.0768,
qwen/qwen3.8-27b 0.0864, meta/muse-spark-1.3 0.0902, meta/muse-spark-open 0.0952, meta/muse-spark-1.1 0.0954,
moonshotai/kimi-k2.7-code 0.0956, z-ai/glm-5.4 0.0987, meta/muse-spark-1.2 0.1195, elorian/glimpse 0.1287.
Current probe models: glm-5.4 4/4; amazon/ergo-1.0 2/4 (0.0677); openai/gpt-6-luna 2/4 (0.0038).
Caveat: 4 pairs per model; the scores are rough.

**Correction (2026-12-11): read METHOD_REVIEW.md section 1 first.** Pair X3_split_mid-w0 has a faulty
answer key: it needs a portable ramp to stand in for an unstaffed lift, a rule the case never states.
On the three sound pairs the 189 models split 0/3: 58, 1/3: 17, 2/3: 40, 3/3: 74. The "4 of 4" list above
mostly marks models that accepted the hidden rule. It is not a strength ranking.
