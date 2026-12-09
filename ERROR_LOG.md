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
