PairBench: purpose and brainstorming summary

PairBench is a simulation lab for deciding when a generative manager should solve a user’s task alone, when it should delegate judgments to a native decision model, and when another decision-model role is worth the time and tokens. The result is a recommendation for a particular job and difficulty level—not a universal model ranking.

The task starts in the user’s language: “Our workshop venue canceled. Keep Friday’s event on without asking attendees to change their plans.” The simulator supplies the records, not a checklist of questions. Figuring out what to ask, which evidence to send, and how to use the answer is part of what the manager is being tested on.

There is one manager throughout. Its partner comes from OpenRouter’s Decisions category, not a text model prompted to say yes or no. If the initial pair fails, the lab can add instances of the same decision model in different roles. The simulator judges the final outcome independently.

User needs addressed
What the user needs to know	What PairBench should tell them
What should I deploy for this job?	The simplest configuration that meets their success, time, and token requirements.
When does my current setup stop working?	Which kinds of complexity cause failures, and whether delegation fixes them or just adds overhead.
What went wrong?	Whether the manager missed the issue, sent incomplete evidence, received a bad judgment, or failed to act on a correct one.
What if an OpenRouter model disappears?	Which available replacement most closely preserves the outcomes and failure behavior they relied on—not merely its average score.
Recommended build steps

Build one task family and its grader first. Pilot recover a disrupted plan. Define success as preserving the user’s stated commitments, not matching a preferred solution. Record meaningful outcomes: workable plan, avoidable breach, unauthorized commitment, or correctly identified that no plan works. Reuse this structure later for needs such as reconciling conflicting records or verifying completed work.

Design difficulty into the cases. Vary dependencies, conflicting evidence, and the number of commitments that must hold together. Include matched cases where one fact changes the right action: step-free access ends at 5 rather than 6, while the event still ends at 6. This tests whether the system uses the decisive fact rather than merely producing a plausible plan.

Run three fair comparisons. Use the same manager, task, and underlying evidence in each:

Solo: The manager solves the task however it chooses.
Solo, parse first: The manager produces questions and evidence packets, answers them itself, then makes the final decision.
Paired, parse first: Replay those same packets to the native decision model; the manager receives its answers and makes the final decision.

The middle run separates the benefit of breaking the problem down from the benefit of delegating judgment. “Parse first” is an observable constraint: the first-stage output contains questions, options, and evidence—not a proposed solution.

Instrument the handoffs. Save the evidence sent, the question asked, the decision returned, and the final action. If the decision model correctly flags that access ends too early but the manager still selects the venue, record an integration failure, not a decision-model error. Keep ambiguous cases unattributed rather than forcing a diagnosis.

Test escalation against an equally funded retry. After a failed pair, fork from the same checkpoint: add a differently tasked instance of the decision model in one branch; let the original pair retry in the other. Give both the same additional budget and feedback, without revealing the hidden answer. Track which failed cases are rescued, cumulative tokens, and elapsed time. Keep a comparable solo-retry baseline.

Expected result

For each task family and difficulty tier, report outcome distributions, total tokens, and wall-clock time. Look for two distinct findings: the crossover, where pairing becomes preferable to solo under the user’s constraints, and the elbow, where another decision-model role stops delivering enough improvement to justify its cost. Neither is assumed to exist.

The first deliverable should be one reproducible comparison with inspectable failures, not a dashboard. “The manager alone is sufficient,” “parsing helps but delegation does not,” and “the specialist was right but the manager ignored it” are all useful results—and lead to different build decisions.
