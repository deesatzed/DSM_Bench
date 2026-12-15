# Real public datasets for the decision-tree idea (checked 2026-12-14)

Files live in `data/public/` (git-ignored). No model calls made; nothing spent.

| Space | Dataset | License (where verified) | Downloaded | Measured profile |
|---|---|---|---|---|
| Flag for review | CUAD v1 (The Atticus Project) | CC BY 4.0, on the original Zenodo record 4595826 | `data/public/cuad/` (106 MB zip) | 510 contracts; 40 label columns, 33 of them yes/no flags labelled by attorneys. Flag rates range from 13 of 510 (Source Code Escrow) to 374 of 510 (Anti-Assignment). Contract length in characters: median 33,143; 90th percentile 122,688; max 338,211 |
| Route requests | CLINC150 (oos-eval) | CC BY 3.0, LICENSE file in the GitHub repo | `data/public/clinc150/` | 10 domains × 15 intents = a built-in 2-level tree. 15,000 train / 3,000 validation / 4,500 test queries, plus 1,000 out-of-scope test queries. Short one-line queries |
| Route requests | Banking77 (PolyAI) | CC BY 4.0, GitHub repo license | `data/public/banking77/` | 77 intents, no hierarchy. 10,003 train / 3,080 test (40 per intent). Short queries |
| Route requests | CFPB Consumer Complaint Database | US government data; "freely available for anyone to use" | **Not usable** | CFPB release notes (Release 24, Sept 2026): narratives were removed from the database. The bulk download link on their page returns 404. Older copies exist elsewhere but carry withdrawn text: not used without owner approval |

## Fit to the tree experiment
- **CUAD** is the strongest real "fuzzy" task: attorney judgment, no exact solver, yes/no flags that read like
  template questions. Risk: long documents. Contract length sets the cost per call, and decision models'
  input limits are not yet checked.
- **CLINC150** has a real 2-level tree (domain → intent) and an out-of-scope class (the "escalate" analogue).
  Risk: short, crowd-written queries that strong models may already near-solve, which would leave little room to improve.
- **Banking77** has many confusable intents, so there is room to improve, but no hierarchy: any tree over it would be ours.

## Free baselines (done, no model calls): `scripts/free_baselines.py`, output `runs/free_baselines.txt`

Classic text classifiers (TF-IDF + logistic regression) trained on this machine. They are the bar a paid
decision-model tree must beat, and a free stand-in for "does splitting into forks cost accuracy?".

**CLINC150** (test: 4,500 in-scope, 1,000 out-of-scope "none of these")

| Method | Questions per query | In-scope accuracy | Out-of-scope caught | Overall |
|---|---|---|---|---|
| flat, one 151-way question | 1 | 91.0% | 15.2% | 77.2% |
| tree, top branch (domain → intent) | 2 | 91.4% | 3.3% | 75.4% |
| tree, top 2 domains | 3 | 91.7% | 5.5% | 76.0% |

Fork 1 (domain) is right 96.5% of the time; fork 2 (intent, given the right domain) 94.8%.

Catching "none of these" by sending low-confidence queries there trades in-scope accuracy for
out-of-scope catches. No cut-off is chosen here:

| Cut-off | 0.0 | 0.1 | 0.2 | 0.3 | 0.4 | 0.5 | 0.6 |
|---|---|---|---|---|---|---|---|
| in-scope accuracy | 91.0% | 90.2% | 87.8% | 85.4% | 82.5% | 78.4% | 74.0% |
| out-of-scope caught | 15.2% | 47.7% | 70.9% | 81.3% | 87.9% | 92.0% | 94.0% |

**Banking77:** flat accuracy 89.4% (3,080 test queries).

**CUAD** (5-fold cross-validation, 510 contracts, 33 flags): median ROC AUC 0.874. 6 of 33 flags are below 0.80:
Most Favored Nation 0.731, Price Restrictions 0.701, Termination For Convenience 0.760, Liquidated Damages 0.757,
No-Solicit Of Customers 0.785, Third Party Beneficiary 0.792. Rare flags have low average precision
(Price Restrictions 0.051, with 15 of 510 flagged). Per-flag table in the output file.

**What this says**
1. Splitting routing into forks did not cost accuracy (91.0% flat vs 91.4–91.7% tree), so the tree shape is viable.
2. The free classifier's weak spot is "none of these" (the escalation analogue). That is where a decision model
   might add value. The free classifier sets the bar: in-scope 91.0% at 15.2% caught, or any point on the cut-off table.
3. On CUAD, the free classifier is weakest on rare, subtle flags. Those are the decision-model test, and the
   bar is the per-flag AUC above.

## Free checks 2 (2026-12-15, no model calls): `scripts/free_checks_2.py`, outputs in `runs/free_checks_2/`

**Stronger free baseline:** sentence embeddings (sentence-transformers/all-mpnet-base-v2; Apache-2.0 per its model
card; run on this Mac) plus logistic regression, compared with the decision model on the same items.

| Task | TF-IDF (basic) | Embeddings (stronger) | Decision model | Paired test, model vs embeddings |
|---|---|---|---|---|
| CLINC, same 550: in-scope / "none" caught | 90.4% / 16% | 95.6% / 42% | 96.7% / 82% | model right on 517 vs 472; p < 0.0001 |
| Banking77, 3,078 | 89.4% | **93.8%** | 91.8% | **embeddings better**: 130 vs 70 right only for one side; p < 0.0001 |
| CUAD, 501 contracts, median AUC | 0.870 | 0.804 | 0.973 | model higher on 33 of 33 flags |

On CLINC, the embedding classifier's cut-off curve comes close to the model's: 93.1% in-scope with 89% caught,
against the model's 95.3% with 89%. At 96% caught it is ahead (91.8% in-scope; the model reaches 91.1% only at 94% caught).
The CUAD embedding baseline is crude (each contract is the mean and maximum of its 1,500-character pieces), so a
better long-document method could do better.

**CUAD at practical settings** (501 contracts × 33 flags: 3,541 flagged pairs, 12,992 not flagged):
- decision model at its natural cut-off 0.5: missed 532 flagged pairs (15.0%); false alarms on 539 (4.1% of unflagged);
- set to catch 95% of each flag: false alarms on 14.8% of unflagged pairs for the decision model, against
  48.9% for the free TF-IDF classifier.
