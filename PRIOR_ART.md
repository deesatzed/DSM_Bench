# Prior art check (2026-12-07)

Searched the web plus one close reading. Not exhaustive. Items marked
*(unverified)* came from a model-extracted summary of the paper's later
sections, not the verbatim text. Check them against the PDF before quoting.

## Closest: AgentOpt v0.1 (arXiv 2604.06296, v2, 15 Apr 2026)

https://arxiv.org/abs/2604.06296 · code: https://agentoptimizer.github.io/agentopt/
(code license not yet checked)

- Picks which model fills each role of an agent pipeline, using a small labeled
  evaluation set. Ten search algorithms compared, including bandits (Matrix UCB-E),
  Bayesian optimization, hill climbing, and an LLM proposing combinations.
- Abstract: best-vs-worst combination cost gap of "13-32x" at matched accuracy;
  UCB-E "reducing evaluation budget by 62-76% relative to brute-force search".
- Setting *(unverified)*: 9 models, at most 2 roles, 9–81 combinations per
  benchmark (HotpotQA, MathQA, GPQA Diamond, BFCL), about 200 examples each.
- Finding *(unverified)*: an LLM guessing combinations from model descriptions
  failed where roles interact. The best combinations differ from standalone model
  rankings.

What it does **not** do (gap for us):
1. Starts cold every time. No prior from model metadata or earlier runs.
2. One model per role. No number-of-agents-per-role or elbow analysis.
3. No stopping rule of the form "untested options are unlikely to beat what you
   have". Its stops are budget-based or leader-separation based.
4. No specialized decision models that return probabilities.
5. Not centred on the developer's current setup.

Use: its selectors are the baseline our funnel must beat, measured by
evaluations spent to find the reference winner.

## Agent-count scaling (supports the elbow idea)

- Yang et al., "Understanding Agent Scaling in LLM-Based Multi-Agent Systems via
  Diversity" (arXiv 2602.03794, ICLR 2026). Identical agents saturate early because
  their outputs are correlated. Mixed agents add new evidence.
- Bertalanič & Fortuna (arXiv 2606.02646). An "effective team size" scaling law:
  extra agents add diminishing *independent* evidence. Closest to our elbow
  predictor. Only the abstract and intro were seen.
- "Towards a Science of Scaling Agent Systems" (arXiv 2512.08296). Returns
  diminish or turn negative past about 45% single-agent baseline. The best agent
  count depends on the model. These numbers are paper-specific.
- arXiv 2601.17311: same-base-model agents share failure modes ("groupthink").

## Other related

- Valid best-model identification via low-rank factorization (arXiv 2605.10405):
  bandits plus predicted scores to cut evaluation calls.
- LLM chemistry for multi-LLM recommendation (arXiv 2510.03930): estimates how
  well models complement each other before running the ensemble.
- Meta-learned model selection in AutoML (arXiv 2504.02119, 2510.01842): use past
  performance and task features to skip exhaustive evaluation.

## Our claimed novelty (to defend)

The combination of four things:
- a warm-start prior learned across tasks and runs
- a predicted elbow for agents per role, from measured error overlap
- native decision models with probability outputs, scored for calibration
- a stopping rule stated as the chance of beating the developer's current setup

Each piece has neighbours in the literature. We have found no single system
that does all four.
