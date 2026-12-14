# Decision trees steered by decision models: design draft (for owner alignment, 2026-12-14)

Status: DRAFT for discussion. Nothing built, nothing spent. Becomes a numbered decision (D27) once agreed.

## In one paragraph

A generator model designs a reusable decision tree once for each kind of task. It chooses the forks, the
branches at each fork, and the question asked at each fork. It assembles these from a fixed library of
critical-thinking question templates. Decision models then walk the tree for every case: at each fork they give
a percentage per branch, and the tree ends in outcomes (book venue X, escalate, ask the user), each with a
percentage. The tree's width and depth set how many decision-model calls a case uses. We measure accuracy,
latency and token use, and compare against the generator working alone.

## Agreed with the owner

- Trees are reusable. They are built once per task type from the task description and rules only, never from a
  specific case, so the tree cannot contain a case's answer. The same tree is used for every case of that type.
- Fork questions come from fixed critical-thinking templates chosen by topic or task type. The generator picks
  and fills templates; it does not write free-form questions.
- The metrics are accuracy, latency and token use. Cost is reported as measured, alongside them.

## Terms

| Term | Meaning |
|---|---|
| Generator | Builds the tree once per task type: the forks, the branches, and the template used at each fork |
| Fork | One decision point = one decision-model call |
| Branches | The options at a fork (2 or more) |
| End results | The tips of the tree; each maps to a final action |
| Path percentage | The branch percentages multiplied along a path; one per end result |
| Pair | The experimental unit: one generator (builder) with one decision model (walker) |

## Template library (first draft, to be agreed)

These are generic critical-thinking moves, worded so they carry over to other domains (for example clinical rules).

| Template | Question shape | Branches |
|---|---|---|
| Confirmed or hedged | "Is <fact> about <item> confirmed, or only expected / hedged / refused?" | confirmed / hedged / refused / not mentioned |
| Latest word | "Which statement about <fact> for <item> is the most recent?" | one per statement found |
| Meets requirement | "Does <item> meet <requirement>, as confirmed?" | yes / no / unclear |
| Strongest candidate | "Which of these remaining items best fits every requirement?" | each item / none / need more information |
| Blocking reason | "Which requirement cannot be met?" | one per requirement |
| Enough to act | "Is there enough confirmed information to act without asking the user?" | act / ask |

## Metrics (every one is already recorded per call: `seconds`, token usage, `cost`)

- **Accuracy:** both twins right (as before); the percentage given to the right end result (can the
  percentages be trusted?); accuracy at each fork where our answer files hold the right answer.
- **Latency:** wall-clock time per case.
  - Walking only the top branch is sequential: time is the sum over the forks visited.
  - Walking every fork can run each level in parallel: time is the sum over levels.
- **Tokens:** input and output per case, including the generator's hidden reasoning tokens. Tree-building tokens
  are reported separately, plus their share per case (build tokens / number of cases).

## What we vary

1. The generator (builder).
2. The decision model (walker).
3. Tree shape: depth 1 to 4, and 2 to 6 branches per fork. Set by us first; letting the generator choose comes
   later.
4. How the tree is walked: top branch only, top 2, or every fork.
5. How much of the case each fork sees:
   - the whole case (about 2,500 tokens per fork in our cases);
   - only the slice that fork needs (one venue's notes and the messages mentioning it).
   
   Token use grows with the number of forks unless forks see only their slice.

## Comparisons

- The generator alone, answering each case directly. Measured earlier: 85–95% of pairs right, up to 15+ seconds
  and about 2,000–4,000 output tokens per answer.
- A depth-1 tree (one fork listing every outcome). This is the earlier one-shot use; liquid was right 49% of
  the time.
- The same tree walked by the generator instead of a decision model. This tests whether decision models add
  anything as walkers.

## Still open (my suggested default in brackets)

1. **End results:** final answers, or does the generator make the final call after reading the path
   percentages? [Final answers. That is the cleanest test, and it keeps the generator out of each case.]
2. **Walking:** top branch, top 2, or every fork? [All three, compared: they trade latency against tokens.]
3. **Plain code for exact rule checks** (time, budget, capacity), or decision-model forks only? [Decision-model
   forks only, for the first test, so results are about the models. A version with code checks comes second.]
4. **Number of end results:** fixed, or free per tree? [Free; the tree shape sets it.]
5. **Pass rules:** to be written with the numbered decision, before any paid run.

## First steps (free, no API calls)

1. Write the template library and one hand-made tree for the venue task.
2. Walk that tree offline with perfect fork answers taken from our answer files. The tree must reach the right
   end result for all 160 twin pairs, or the design is wrong.
3. Only then, a small paid run with its pass rules written first, for the owner to approve.
