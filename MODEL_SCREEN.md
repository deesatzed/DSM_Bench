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

## Scoring on 4 more pairs (partial, runs/score/2026-12-09T180909)
Pairs: X1_addons-w0, X2_split-w0, X3_split_mid-w0, X4_split_top-w0 (one per harder setting), solo.
Only the 67 cheapest models finished all 4 before the run broke (see ERROR_LOG.md); 4 more are partial.
Pairs right out of 4, 67 models: 0: 26, 1: 8, 2: 12, 3: 16, 4: 5.
Per pair, correct of graded: X1 33/71, X2 37/70, X3_split_mid 11/69 (26 escalated a
workable case), X4_split_top 21/68 (3 cut off).
4 of 4: tencent/hy4-flash, anthropic/claude-haiku-5.5, z-ai/glm-5.3-flash, thinkingmachines/inkling-2-mini,
meta/muse-ember. Not yet scored: everything priced above these, including glm-5.4 and ergo-1.0.
Caveat: 4 pairs per model; the scores are rough.
