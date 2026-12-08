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
