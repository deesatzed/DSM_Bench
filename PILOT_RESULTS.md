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
