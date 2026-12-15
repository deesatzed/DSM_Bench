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
