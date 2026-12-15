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
- The metrics are accuracy, latency and token cost (measured dollars per case). Raw token counts are kept for
  diagnosis only. Decision models are cheap, so what matters is the dollar cost, not the token count.
- Pruning is part of the design: parts of a case that have no bearing on the next level are cut before the next
  fork sees them (see "Pruning" below).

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
| Bearing | "Does this section bear on <next decision>?" | keep / drop |

## Metrics (every one is already recorded per call: `seconds`, token usage, `cost`)

- **Accuracy:** both twins right (as before); the percentage given to the right end result (can the
  percentages be trusted?); accuracy at each fork where our answer files hold the right answer.
- **Latency:** wall-clock time per case.
  - Walking only the top branch is sequential: time is the sum over the forks visited.
  - Walking every fork can run each level in parallel: time is the sum over levels.
- **Token cost:** measured dollars per case (OpenRouter's per-call `cost`), including the generator's hidden
  reasoning. Tree-building cost is reported separately, plus its share per case (build cost / number of cases).
  Raw tokens are kept for diagnosis.

## What we vary

1. The generator (builder).
2. The decision model (walker).
3. Tree shape: depth 1 to 4, and 2 to 6 branches per fork. Set by us first; letting the generator choose comes
   later.
4. How the tree is walked: top branch only, top 2, or every fork.
5. Pruning (below).

## Pruning: deciding what each level does not need to see

A case holds 12 venues and 20 messages (about 2,500 tokens). Most of it has no bearing on any one fork.
There are three ways to cut it; they are compared, not assumed:

| Option | Who prunes | When | Extra calls |
|---|---|---|---|
| A. Split by design | The generator, while building the tree. It splits the task into component parts (one sub-tree per requirement, and per candidate), and tags each fork with the sections it needs, e.g. "this venue's notes + messages that mention it". | Once per task type | None |
| B. Prune by decision | A decision-model fork using a "Bearing" template: "Does this section bear on the next decision?" (keep / drop). Dropped sections are not passed down. | Per case, at run time | One cheap call per section or group |
| C. Prune whole branches | An upper fork that rules out an item ends that item's sub-tree (e.g. a venue that cannot seat 90 is not checked for lift hours). | Per case, at run time | Negative: fewer calls |

The baseline is no pruning: every fork sees the whole case.
Cutting a case into sections (one venue's notes, the messages mentioning it) is plain text matching on names.
It is mechanical, not a judgment.
Risk to measure: a wrong prune can hide the decisive fact. We count how often the decisive fact of a twin pair
was pruned away, because that error cannot be recovered.

## Comparisons

- The generator alone, answering each case directly. Measured earlier: 85–95% of pairs right, up to 15+ seconds
  and about 2,000–4,000 output tokens per answer.
- A depth-1 tree (one fork listing every outcome). This is the earlier one-shot use; liquid was right 49% of
  the time.
- The same tree walked by the generator instead of a decision model. This tests whether decision models add
  anything as walkers.

## Independent review (2026-12-14): holes found and how each is fixed

Written as an outside reviewer would. The severity says whether the hole could make the result wrong (critical),
weaken it (major), or just needs care (minor).

| # | Hole | Severity | Fix |
|---|---|---|---|
| 1 | **The strongest cheap competitor is missing.** Our task has an exact solver. One cheap model call can pull out every venue's facts as a JSON table, and then code solves the case exactly. If that beats the tree, the tree adds nothing on this task. | Critical | Add the "read once, code solves" arm: one cheap generator call extracts all facts, then our solver decides. The tree must beat it on cost or latency at equal accuracy. |
| 2 | **Repeats the lesson we just learned.** Default 3 ("decision-model forks only") would ask a one-pass model to do arithmetic and time comparisons: lift 13:00–18:00 against the event, budget plus add-ons, linked-room capacity. | Critical | Flip default 3. Decision models only read and interpret: which value is stated, confirmed or hedged, which message is the latest. Code does every comparison and sum. Forks pick among candidate values that code finds in the text (e.g. "venue_c's confirmed end time: 17:00 / 18:00 / not stated"). |
| 3 | **A fixed tree cannot hold a variable case.** Cases have 12 venues and 20 messages; "one branch per statement found" changes per case. | Major | A tree is a reusable schema with "for each venue" and "for each requirement" steps. Code expands it per case by name (mechanical). Calls are counted after expansion. |
| 4 | **Call count can explode.** 12 venues x 6 requirements x 2 reading steps = 144 calls per case before pruning; latency and rate limits (we saw 43 of 240 calls refused) follow. | Major | Order checks so the cheapest disqualifier runs first. Pruning C (stop checking a ruled-out venue) is on by default. Hard cap on calls per case. Calls, cost and latency reported per case. |
| 5 | **Errors compound along a path.** 10 forks at 95% each give about 60% end to end. | Major | Keep paths short (each venue: about one reading step per requirement). Report accuracy per fork and check that it predicts end accuracy. Low-confidence forks take a fallback path (re-read, or hand that one item to the generator); the fallback's cost is counted. |
| 6 | **Path percentages are not probabilities yet.** Multiplying assumes independent forks and trustworthy percentages. Liquid gave "none" 93% on cases where it was often wrong. | Major | Call them scores, not probabilities, until a calibration check on separate cases shows they can be trusted. Report calibration per fork. |
| 7 | **Teaching to the test.** I know the 12 kinds of difficulty our case generator plants (slang, sarcasm, polite refusal, correction chains, price arithmetic...). A hand-made tree or templates could mirror them. | Major | The hand-made tree is used only for the offline logic check. The tree that is scored is built by a generator from the task description and house rules only. Templates are written before looking at the difficulty list, from general critical-reading moves. Scoring uses held-out cases (stress_v3b, stress_v3c). |
| 8 | **Wrong showcase.** After extraction, venue booking is solvable by code, so decision models may add little here. Their natural home is fuzzy criteria with no exact solver. | Major | Keep venue booking as the first, well-measured test (exact answers per fork). Name a second, real task with fuzzy criteria and human labels before claiming general value (free search of public labelled datasets first). |
| 9 | **Too many arms for 160 pairs.** Generator x decision model x shape x walk x pruning repeats the many-weak-tests pattern that cost us before. | Major | Stage it. Stage 1 fixes one generator, one decision model, one shape, top-branch walk and pruning A+C, against 3 comparison arms (generator alone, read once + code, depth-1). Further factors only if stage 1 passes. One primary comparison, written down first. |
| 10 | **One tree build is a sample of one.** The generator's tree varies between builds. | Minor | Build 3 trees; report the spread; score the median build. |
| 11 | **Template wording effects.** Decision models may be sensitive to phrasing. | Minor | Two wordings per template in the offline/first check; keep the better one fixed before scoring. |
| 12 | **Latency depends on the network and on rate limits,** not just the models. | Minor | Report the sum of call times and wall-clock time at a fixed concurrency. Record the serving provider per call (the gap found in D23). |
| 13 | **API limits.** The Decisions API is alpha. It allows 2–10 score levels, and some models have 8k–16k context. | Minor | Pruning keeps each fork's input small. The validator already mirrors the limits. A refusal is counted as a failed fork, not dropped. |
| 14 | **What counts as success is undefined,** so any result could be spun as a win. | Critical | REVISED with the owner: no arbitrary cut-offs. Fixed in advance: the graphs (pair accuracy against cost per case, and against latency, with 95% intervals) and one test: is the tree setup *beaten outright*, i.e. is some other setup at least as accurate, cheap and fast, and clearly better (beyond chance) on at least one? Beaten outright means "no" on this task. Otherwise the owner judges the trade-off from the graphs. The spending cap and stop rule are still fixed first. |

### What changes in the plan
- Default 3 is reversed: code does all comparisons and arithmetic; decision models only read and interpret.
- New comparison arm, the one to beat: "read once + code".
- The tree is a schema expanded per case; the call cap and cheapest-first ordering are on.
- Stage 1 is small (one tree arm against three comparisons). The graphs, the "beaten outright" test and the spending cap
  are written first; the owner judges any remaining trade-off from the data.
- The scored tree is built by a generator, never by hand; templates are fixed before looking at the case
  generator's difficulty list.

### What this review cannot fix
- The venue task is synthetic and of our own making. A second, real task is needed before any general claim.
- If "read once + code" wins, the honest conclusion is that decision-model trees are not worth it for tasks an
  exact solver can finish. Their value would then have to be shown on fuzzy tasks.

## Learned tree (classic classification tree), added 2026-12-14 at the owner's request

**Idea.** Use the standard decision-tree method (CART, as in scikit-learn) instead of having the generator design
the tree by reasoning. The generator *proposes* candidate yes/no questions from the templates. Decision models
*answer* them; their percentages become the columns of a table. Then the data decides which questions to ask,
in what order, and where to prune.

| Classic tree | Here |
|---|---|
| feature (a column) | template question answered by a decision model |
| split threshold | cut-off on the answer percentage |
| leaf | end result (venue works / does not) |
| depth limit | decision-model calls per venue (only the questions on the path are asked) |
| cost-complexity pruning | the pruning the owner asked for, by a tested method |
| feature cost | each question's measured call cost and latency |
| soft tree | "walk every fork" mode |
| random forest | voting |

**Unit:** one venue in one case ("does this venue work?"). Label: the venue appears in the truth `feasible_plans`.
The case answer follows: book the venue that works, or escalate if none does.

**Plan if it goes ahead:** fit on stress_v3, test on stress_v3b and stress_v3c (different worlds, so twins never
straddle train and test). Compare with the generator alone, "read once + code", and the generator-designed tree.
Training cost is set before any run by a labelled formula: questions × venues × cases × measured price per call.

**Closest published idea:** concept bottleneck models (a model answers human-readable intermediate questions, then
a simple model decides). What we add is the per-question cost and latency.

### Free oracle check (done, no API calls): `scripts/oracle_tree.py`, output `runs/oracle_tree.txt`

Features taken from the TRUE values, not from model answers. This is the best case for the method. Train: 2,240
venues in 160 cases. Test: 5,040 venues in 240 cases (2.4% of venues work; half the cases are escalations).
Always answering "does not work" scores 97.6% of venues and 50.0% of cases, so the case figure is the one to read.

| Features | Depth | Venue accuracy | Whole case right | Questions per venue (mean) |
|---|---|---|---|---|
| raw numbers (22 listed fields and event requirements) | any | ≤ 97.6% | ≤ 50.0% | — |
| 13 reading questions (+ cost headroom by code) | 3 | 98.0% | 57.1% | 2.81 |
| same | 6 | 98.5% | 69.2% | 3.86 |
| same | 8 (best) | 99.7% | 94.6% | 4.03 |
| same | no limit | 99.6% | 92.1% | 4.03 |

**What it shows:**
1. On raw numbers the tree learns nothing beyond "always no": a tree cannot compare two columns (capacity against
   attendees). The questions must be phrased as comparisons, so the question design carries the work.
2. With well-phrased questions and perfect answers, a learned tree gets 94.6% of whole cases right with about
   4 questions per venue. That is the ceiling: real decision-model answers can only lower it.
3. It does not reach 100%, although exact code (`check_plan`) does by definition. With only about 80 working
   venues to learn from, the tree learns some rules wrongly (its printed tree contains an odd branch: "seats
   everyone on its own AND could also link a second room → does not work").
4. So, on this task, a learned tree is a worse copy of the exact rules. Its real use would be tasks with no exact
   rules, which again points to finding a real, fuzzy second task.

## Still open (my suggested default in brackets)

1. **End results:** final answers, or does the generator make the final call after reading the path
   percentages? [Final answers. That is the cleanest test, and it keeps the generator out of each case.]
2. **Walking:** top branch, top 2, or every fork? [All three, compared: they trade latency against tokens.]
3. **Plain code for exact rule checks** (time, budget, capacity)? [REVISED after review: yes. Code does every
   comparison and sum; decision models only read and interpret (review items 2 and 8).]
4. **Number of end results:** fixed, or free per tree? [Free; the tree shape sets it.]
5. **Pass rules:** to be written with the numbered decision, before any paid run.

## First steps (free, no API calls)

1. Write the template library and one hand-made tree for the venue task.
2. Walk that tree offline with perfect fork answers taken from our answer files. The tree must reach the right
   end result for all 160 twin pairs, or the design is wrong.
3. Only then, a small paid run with its pass rules written first, for the owner to approve.

## Stage 1 paid plan on CLINC150: DRAFT, NOT APPROVED, nothing will run without the owner's written OK

**Question:** can a decision-model tree route real requests (domain → intent, or "none of these") better than the
free classifier (DATASETS.md), at a measured cost and latency?

1. **Probe (2 calls):** one choice question with 11 options and one with 16, to learn whether the Decisions API
   accepts that many. If not, fork 2 splits into two smaller forks and the plan is rewritten before going on.
2. **Sample:** 550 CLINC test queries, fixed before the run with seed 0: 3 per in-scope intent (450) plus 100 out-of-scope.
3. **Tree (hand-written, fixed prompts):** fork 1 picks one of 10 domains or "none of these". Fork 2 picks one of
   that domain's 15 intents. Walks: top branch (2 calls per query); top 2 (adds fork 2 for the 2nd domain, 3 calls).
4. **Model:** one decision model, picked by the owner from the live catalog (`?output_modalities=all`).
5. **Recorded per call:** answer probabilities, seconds, cost, provider.
6. **Cost by formula** (measured price per call from earlier runs, liquid $0.000108; arithmetic, not an estimate):
   2 + 550 × 3 = 1,652 calls × $0.000108 = $0.18. **Hard cap $0.50**; the run stops if reached.
7. **Judged by a pre-set graph, not a fixed cut-off:** in-scope accuracy against out-of-scope caught, with the free
   classifier's cut-off curve drawn on it. "Beaten outright" means the tree's point is above and right of the
   free curve. Otherwise the owner judges the trade-off from the graph, alongside cost and seconds per query.
8. **Data sent out:** CLINC queries only (public, CC BY 3.0, crowd-written, no personal data).

**Stage 1 result (D27, run 2026-12-15, $0.019 measured):** the tree beat the free classifier outright on the pre-set
graph. Top-2 walk: in-scope 96.4% vs 90.4%; out-of-scope caught 76% vs 16%; $0.0000345 and 0.29 s median per
query. Full table and caveats in DECISIONS.md D27; graph in `runs/clinc_tree/2026-12-15T065111/graph.png`.

**Tree vs one flat call (D28, $0.016 measured):** one decision call choosing from all 151 options did as well as the
tree (517 vs 510 of 550 right; p = 0.265), cheaper ($0.0000282 vs $0.0000345 per query) and faster (0.16 vs 0.29 s).
On this task the tree adds nothing; the decision model's own choice is what beat the free classifier. A tree would
need a task where one question cannot hold every option, or where forks must read different evidence.

**CUAD (D29, $0.855 measured):** on 501 contracts and 33 attorney flags, one decision call per contract (median
AUC 0.973) and split-and-combine (0.974) both beat the free classifier (0.870) on all 33 flags. Splitting added no
accuracy (p = 0.296) and doubled cost; it is needed only for documents over the model's input limit.
**Where this leaves the tree idea (owner to judge):** across both real tasks, the measured value came from the
decision model reading text against clear definitions, not from tree structure. Trees or splits were neutral in
accuracy and cost more.
