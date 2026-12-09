# PairBench — decisions

Decisions the owner has made. Changing any of these needs the owner's approval.
Brainstorm notes (`pretask.md`, `pretht.md`) are background only, not a spec.

## D1. Objective (agreed 2026-12-07)

> Given a task type and a developer's current model setup, recommend the few
> generator + decision-model configurations most likely to beat it, and how many
> decision agents per role are worth paying for. Run only a small fraction of all
> combinations, then confirm the recommendation by testing it.

The benchmark is not the product. Benchmark runs are the data that trains the
recommender and proves it works.

Why: new generative and decision models arrive weekly (OpenRouter on 2026-12-07:
472 text-output models, 48 decision models). Developers keep their current
combination and swap one or two models, so they never explore the full range.

## D2. Method shape (agreed 2026-12-07)

A funnel, cheapest stage first:
1. Rule filters: context window too small for the evidence, unsupported input type,
   over price/speed cap, unpinnable `~latest` alias. Each exclusion records a reason.
2. Learned predictor: a predicted score *range* for each surviving configuration,
   from model metadata plus all earlier runs.
3. Monte Carlo selection: sample plausible outcomes, estimate each configuration's
   probability of beating the developer's current setup, test the most promising
   or most informative.
4. Run, update, repeat. Stop when the estimated chance that any untested
   configuration beats the current one by the chosen margin is below a threshold.
5. Elbow prediction: measure 1, 2, 3 decision agents, measure how much their errors
   overlap, fit the curve, and predict where adding agents stops helping. To be
   tested; may not hold when agents have different roles.

## D3. First deliverable (agreed 2026-12-07)

A one-time proof that the shortcut works, on one task type: does the funnel find
the same winner as a much larger reference sweep while running far fewer
configurations?

## D4. Tasks come from us first (agreed 2026-12-07)

Our own simulated task types first, because the ground truth is known.
Developers bringing their own test cases come later.

## D5. Success measure (agreed 2026-12-08)

Primary score is the matched-pair success rate: a pair counts only when both twin
cases are answered correctly.

Token limit and minimum gain (owner, 2026-12-08):
- In our experiments there is no real limit. Provisional caps exist only to stop
  runaway calls; they are labelled in the code and raised when an experiment needs it.
- Every run records actual tokens, cost and time, so any limit can be applied afterwards.
- In the product, the token or cost limit and the minimum gain worth switching for
  are inputs each developer gives per task. They depend on the task and on model prices.
  Results are reported across a range of thresholds rather than one fixed value.

## D6. First task type: disrupted-plan recovery (agreed 2026-12-08)

## D7. Baseline to beat: AgentOpt selectors (agreed 2026-12-08)

Matrix UCB-E and Arm Elimination (PRIOR_ART.md). Our funnel must find the reference
winner with fewer evaluations.

## Model picks (2026-12-08, owner's, in git-ignored `.env`)

- Decision: liquid/d1.3-ultra, microsoft/microsoft-decision-1.1, google/gemini-decision-1
- Generators: z-ai/glm-5.4, amazon/ergo-1.0, google/gemini-4-hydrogen

## D8. Spending rule for model choice (owner, 2026-12-08)

Until the method is nailed down, no models priced at $40 per million output tokens
(or similar top-tier pricing). Difficulty probes use x-ai/grok-4.7 plus the three
generators in `.env`.

## D9. Stress ladder approved (owner, 2026-12-09)

Find where accuracy drops by raising one dial at a time: number of venues, irrelevant
messages, components stacked on several facts, number of facts that must all hold,
and reasoning components (arithmetic, time arithmetic, multi-hop, insufficient
evidence, combined plans). Same four probe models as batch 1.

## D10. Blind human check is done by the owner (2026-12-09)

## D11. Regional wording included, with the locale stated in the case (owner, 2026-12-09)

## D12. Decision agents 2-7: roles, tested in a small designed experiment first (owner, 2026-12-09)

Test both (a) the same decision model in different roles and (b) different models
mixed across roles. Before any large sweep, run a small, deliberately designed set
of experiments that separates the effect of role from the effect of model.

Owner choices for the line-up experiment (2026-12-09): run it with both the strongest and
the weakest generator from the stress ladder; the generator makes the final call.

## Open (need the owner's input)

- None at the moment.
