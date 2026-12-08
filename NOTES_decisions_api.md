# OpenRouter Decisions API — what the docs say (read 2026-12-07)

Source pages:
- https://openrouter.ai/docs/api/api-reference/alphadecisions/submit-a-decisions-request.md
- https://openrouter.ai/docs/guides/community/multimodal-decisions.md

Nothing here has been confirmed by a live call yet.

- `POST https://openrouter.ai/api/alpha/decisions`, Bearer key. Marked
  "Alpha: the shape may change."
- Listing: `/api/v1/models?output_modalities=decisions`. Decision models are left
  out of the default list. 48 were listed on 2026-12-07.
- Request: `model`, `state` (string, JSON object, or array; multimodal parts
  allowed), and `questions` (map of id to typed question):
  - `noul`: yes/no, returns a single probability
  - `choice`: needs `criteria` {option: guidance}, returns a probability per option
  - `score`: needs ordered `criteria` levels, returns a probability per level plus
    the expected score
  - `box`: image bounding box, TypeSafe only
- Response: one answer per question, with an optional `confidence` (its meaning
  is undocumented), or `{"type":"refusal"}`. `usage` has input_tokens,
  output_tokens and `cost`; the reference calls the cost unit "credits".
- No calibration evidence in the docs. Only model descriptions claim it.
- No decisions-specific rate limit is documented.

Implications for the build:
- Probability outputs can be scored against simulator ground truth (Brier score
  or log loss) per question. That is a cheap, direct signal for the predictor.
- The "manager" has to turn tasks into noul/choice/score questions. That is the
  parse step from the brainstorm notes.
- Small context windows (8k–16k on several models) limit `state` size, which
  feeds the rule filters.
