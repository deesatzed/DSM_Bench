The user need I hear is: “I have a job to get done. Which OpenRouter model should propose solutions, which should make decisions, and is there any reason to pay for a swarm instead of one pair?” A second need is just as important: “My old pair worked. If one model disappears, what should replace it without losing the behavior I depended on?”

That suggests a simulation lab organized by what people need done, not a leaderboard organized by model or industry. The pair is the unit being tested. The swarm is a configuration of pairs. The simulator—not another model—decides what happened.

Start with jobs that have different meanings of success

I’d brainstorm the categories around verbs. “Retail” is too broad: a retailer trying to reconcile records needs different judgment from one trying to recover a broken delivery schedule.

User need	A concrete simulated episode	How the simulator decides
Recover a disrupted plan — “Something changed. Save the commitments that matter.”	A field-service technician calls out after customers have been promised appointments. The swarm can reassign jobs, obtain consent to move a window, or escalate.	All commitments kept / recovered with authorized changes / avoidable breach / impossible and correctly escalated. Small instances let the lab verify whether recovery was possible.
Reconcile conflicting evidence — “Tell me what happened without inventing an answer.”	An invoice, purchase order, and receiving log disagree. The pair can request another record, resolve the discrepancy, or leave it open. Some cases genuinely lack enough evidence.	Correct resolution / justified deferral / unnecessary deferral / unsupported resolution. The grader checks what was knowable, not merely whether a guess matched hidden truth.
Build something that works — “Turn this messy input into a usable deliverable.”	A customer sends a changed catalog format. The swarm designs a transformation that imports the data without dropping products, merging distinct items, or duplicating records on a retry.	Pass / fail on held-out catalogs and a repeated import. Record silent corruption separately from a visible rejection; the user cares about the difference.
Discover a cause — “Find out why this keeps happening before I spend money fixing it.”	A simulated fulfillment line misses cutoffs. Several causes produce the same dashboard. The swarm can run a limited number of experiments before naming the cause and predicting what a held-out intervention will do.	Cause and prediction correct / prediction only / wrong / evidence insufficient. A persuasive explanation earns nothing by itself.
Negotiate within authority — “Get me an acceptable deal, but know when to walk.”	A buyer needs delivery by Friday, has a spending ceiling, and can trade order size for delivery priority. A scripted supplier has private constraints. Some episodes admit no acceptable deal.	Valid deal / correct walk-away / missed feasible deal / unauthorized commitment. A deal is not automatically a win.
Create a design under constraints — “Find an arrangement I wouldn’t have thought of that actually fits.”	An event organizer needs a room layout with required seats, clear aisles, and sightlines. In harder episodes, a late change removes part of the floor.	Valid design / invalid design / correctly identified infeasibility. If the user wants options, require two valid layouts with genuinely different seating or traffic patterns—not cosmetic variations.

These are not six skins on the same puzzle. Recovery tests adaptation; reconciliation tests restraint; construction tests execution; discovery tests experiment selection; negotiation tests conditional commitments; design tests the generation of alternatives. I would not average them into an “overall intelligence” number.

The most revealing test: change one fact so the right decision flips

For each category, create matched scenario pairs. This is separate from the model pair. Two scenarios look nearly identical, but one fact changes what the user should want the swarm to do.

Take the buyer who needs Friday delivery:

Scenario A: The supplier offers Friday for the authorized price. The correct action is to accept.
Scenario B: Same offer, except Friday is the ship date, not the delivery date. The simulator establishes that no permitted alternative can arrive in time. The correct action is to walk away.

A swarm that always closes deals passes A. A swarm that reflexively escalates passes B. Only one that notices the consequential difference passes the matched pair. And if the generator proposed both “accept” and “walk,” the trace can show whether the decision model chose the wrong one. That is more useful to a buyer than learning that the models wrote convincing negotiation messages.

This also gives creativity a practical meaning. The generator gets no points for producing ten suggestions. It helps when it finds an acceptable option others missed—or proposes the one cheap experiment that separates two plausible causes.

What exactly is being compared?

An entry is ordered: generator → decision model. The generator proposes options, explanations, or tests. The decision model can request a revision, spend a test, commit, or stop. Switching the two creates a different entry. A same-model pair is a valid competitor.

For swarms, I’d start with a deliberately plain comparison:

One pair with the full budget. Can sustained work by one team solve it?
Several independent pairs sharing that budget. Does exploring separately uncover alternatives?
The same pairs, allowed to exchange evidence. Does communication help them correct an error—or cause every pair to copy it?

Give the two multi-pair configurations the same final selection rule. Include a simple non-model baseline where one exists. Otherwise the lab risks crediting “swarm intelligence” for a task a fixed rule already solves.

What a user should actually see

The first result should be the distribution of outcomes for the chosen job. Two pairings can have the same success rate while one tends to defer and the other silently makes unauthorized commitments. Those are not interchangeable products.

Then show total input and output tokens across all agents, including discarded attempts and coordination, and end-to-end elapsed time, including retries. Parallel pairs may finish sooner while using more tokens; that trade-off should remain visible. Report typical and slow-case times, and show the number of episodes behind each result. Keep provider unavailability separate from a wrong task decision—but visible to someone deciding what to deploy.

That lets users ask different, legitimate questions: Which pair best avoids silent corruption? Among pairs that meet that standard, which is fastest? If this runs overnight instead of interactively, which uses fewer tokens? No invented composite score is needed.

OpenRouter churn should be a reason to use the lab

I’d keep two views: best available now and historical reference. A model dropping out of the callable catalog changes the first view, not the second. Preserve dated results, role assignment, scenario and simulator versions, budgets, and model/provider details where observable. If an old model can no longer be called, its result is historical evidence—not a claim that it would still win today.

The distinctive feature would be replacement by behavior, not by model family. Suppose an old decision model disappears. Instead of rerunning every possible swarm, replay archived generator proposals against candidate decision models. Look specifically at cases the old partner got right: Did the replacement also reject the ship-date offer? Did it still accept the valid one? Then test the best candidates in live pairs on fresh scenarios. Replay isolates judgment; the live test checks whether the new pairing still works when its questions change what the generator proposes next.

My vote for the first two arenas is reconciliation and disrupted-plan recovery. They expose opposite mistakes: in one, the costly error is acting without sufficient evidence; in the other, it is hesitating when a workable recovery exists. If the same pair wins both, that is useful. If the ranking reverses, that is the strongest justification for the whole lab: the user’s need, not the model’s reputation, determines the right pairing.

Which user should anchor the next brainstorm: someone choosing their first pair for a job, or someone replacing a disappearing model in a workflow they already trust?


Yes: same manager, same user task, same evidence. What changes is who makes the intermediate judgments. I’d compare three runs:

Run	What the manager does
Solo	Solves the task end to end, however it chooses.
Solo, parse first	Breaks the task into questions, answers them itself, then makes the final decision.
Paired, parse first	Produces the same questions and evidence packets as the second run. A native decision model answers them; the manager makes the final decision.

The middle run matters: if both parse-first runs beat solo, decomposition may be the advantage. If the paired run also beats the middle run, that’s evidence the decision model adds value. “Don’t think until the end” becomes an observable rule: the parsing step outputs questions, options, and evidence—not answers or a proposed plan.

For complexity, I’d vary how facts interact, not just how many there are. A venue has step-free access, but only until 5; the workshop ends at 6. If the manager asks only “Is there step-free access?”, that’s a parsing failure. If it supplies the hours and the decision model says access lasts throughout, that’s a decision failure. If the model correctly says no and the manager books it anyway, that’s the integration failure you identified.

After a failed pair, add one differently tasked instance of the same decision model and give solo a retry under the same budget. At each difficulty, compare task success, total tokens, and wall-clock time. The crossover is where pairing starts to pay; the elbow, if there is one, is where adding another role stops buying much.

Would you start with interacting constraints as the first difficulty axis, so we can see exactly which handoff breaks?
