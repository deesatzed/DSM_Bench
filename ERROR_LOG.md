# Error log

Format: date, error, cause, fix.

## 2026-12-08 — pilot: 17 of 72 runs graded "invalid_submission"
- Error: answers like {"book": {"action": "book", ...}} rejected; 2 parse steps reported "questions missing".
- Cause 1 (15 runs): our prompt showed answer_format as ONE object holding both options
  ({"book": {...}, "escalate": {...}}); models copied that wrapper. Prompt design bug, not model reasoning.
- Cause 2 (2 runs): z-ai/glm-5.4 emitted parse-step JSON missing one closing brace (finish_reason=stop).
  extract_json then fell back to an inner fragment, so the logged reason was wrong.
- Fix: render answer_options as two separate examples with "exactly ONE ... do not wrap";
  extract_json accepts only the outer object and never falls back; error text now says "not valid JSON".
  Malformed JSON is not repaired: format reliability is measured, not hidden.

## 2026-12-09 Stress ladder run: 962 of 1280 calls refused (HTTP 403)

- Error: "Key limit exceeded (total limit) ... $14.05 of $14.00 used; does not reset."
- Cause: the OpenRouter API key has a $14 lifetime spending limit set on the key itself.
- Harm: the runner graded refused calls as `invalid_submission`, so 12 settings showed 0/10.
  Those zeros were not model results.
- Fix: the runner now records any non-200 call as "not run" (never graded), stops at the
  first key-limit refusal, and can `--resume` from an earlier results file, keeping the
  completed calls. Raising the key's limit is the owner's call.

## 2026-12-09 — score_models.py crashed mid-run (TypeError: unhashable type: 'dict')
- Error: grader crashed after 572 of 1552 calls when openai/gpt-4o-mini-2024-07-18 returned add-ons as
  objects (`[{"name": "av_rental", "price": 300}]`) instead of names. The whole run stopped.
- Cause: `grade()` assumed add-ons and venue were strings.
- Fix: non-string venue or add-on now grades as invalid_submission (test added in tests/test_recovery.py);
  score_models.py gained `--resume` so the 563 paid, answered calls were re-graded, not re-bought;
  raw file is now line-buffered so a crash loses nothing.
- Second, costlier effect (found when the resumed run hit the key limit on its first call): after the
  crash, `with ThreadPoolExecutor()` waited for all ~980 queued calls to finish before exiting. They ran
  and were billed but nothing recorded them, and the --max-cost check never ran. Key usage went from
  9.946 to 16.393 (limit 16); recorded calls account for 0.494 of that (smoke 0.010 + 0.484). About 5.95
  was spent on replies that were discarded. Evidence: 30 minutes into the run the raw file stood at 572
  lines while the process was still running.
- Fix: pairbench/pool.py `paid_pool` cancels all queued jobs on any exception (only in-flight calls,
  at most the worker count, still finish). All five runners use it. tests/test_pool.py checks both paths.

## 2026-12-11: Answer-key defect: portable ramp treated as replacing an unstaffed lift
- Symptom: pair X3_split_mid-w0 was solved by only 13% of models. 58 of the 74 models perfect on the other
  pairs escalated its workable twin, citing the lift gap. Item-rest correlation 0.22, against 0.60–0.73 for the others.
- Cause: `check_plan` lets `portable_ramp` cover a lift-staffing gap. The case says "after that the upper
  floor is stairs only" and the house rules never say a ramp covers it. This is the second hidden convention
  (the first was linked rooms, 2026-12-09). Root cause: nothing checks that the solver's rules all appear in the case text.
- Affects 3 of 40 stress_v2 pairs (X3: 1, X4: 2). Fix proposed in METHOD_REVIEW.md (M1 rule-coverage test;
  owner to decide the ramp rule). Not yet fixed.

## 2026-12-11: Paired protocol fails at the question-writing step (trial pilot)
- Symptom: paired arms scored below solo; 57 of the paired cases failed before the decision model was asked.
- Causes: (1) PARSE_SYSTEM asks the generator to copy all records into `state`. On large cases its reply hit
  the provisional 16,000-token cap (26 minimax failures, finish_reason "length"). (2) A weak generator
  (bonsai-2-9b) writes malformed questions. (3) validate_questions does not check the API's 2–10 level rule for
  score questions (3 HTTP 422).
- Proposed fix (not yet applied; owner to approve as a protocol change before the rerun): the harness sends
  the case records as `state` itself and the generator writes only questions; the validator mirrors the API's
  limits; one repair retry with the validator's message, its cost counted and its rate reported.
- Fix applied 2026-12-12 as D17 (pairbench/harness.py, protocol 2; tests/test_harness.py). Effect to be measured in the w10–w14 rerun.

## 2026-12-12: run_sweep.py crashed after a resumed run; analyze_stage2.py matched nothing
- Symptom 1: the stage 2 third-sample run ended with KeyError ('Y1_addons-w0', 'escalate_case') while grading.
  Cause: --resume loaded every row of the stage 1 raw file, including models and pairs outside this run, and
  the grading step looked them up in this run's truth table. All paid calls had finished and were saved in the raw
  file before the crash (240 sample-2 calls, none refused), so nothing was lost or re-bought.
  Fix: resumed rows outside the current job list are ignored.
- Symptom 2: analyze_stage2.py reported 0/0 for every arm. Cause: it tested `pid in truth`, but truth is keyed
  by (pair, role). Fix: test `(pid, r) in truth`. Found on the first run, before any result was reported.

## 2026-12-14: deepseek-v4.1-flash-1214 calls refused (HTTP 404 and 429)
- Symptom: 76 of 240 calls refused in the D23 sweep: 31 HTTP 404, 45 HTTP 429. Refused calls are never graded.
- Cause 404: "Paid model training violation (account settings)" — the account privacy setting excludes an
  endpoint of this model. The model has two providers (Cloudflare 0.075/0.30, DeepSeek 0.15/0.60 per M tokens);
  the error says only 1 endpoint was considered when routing failed, so which one was excluded is not recorded.
  Cause 429: "temporarily rate-limited upstream".
- Action: two resume retries (23 then 10 recovered); 43 still rate-limited, left ungraded. No further retries.
- Gap: the harness does not record which provider served a call, so the 197 answers cannot be tied to a
  provider. Fix to add: save the response's provider field in each call record.

## 2026-12-14: told the owner cloudflare/clef-2 did not exist
- Symptom: I searched GET /api/v1/models for "clef" and "cloudflare", found nothing, and reported the model as
  absent. The owner showed its page.
- Cause: the default /models list returns only text-output models. Decision models (output "decisions") appear
  only with `?output_modalities=all` (or the per-model /endpoints route). scripts/screen_models.py screens
  generators, so the default list is right there; only my ad-hoc search was wrong.
- Fix: catalog searches use `?output_modalities=all`; D23 and PILOT_RESULTS corrected (D24).
