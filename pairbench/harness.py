"""Run configurations on recovery cases via live OpenRouter calls.

Configurations:
  solo    generator reads the case and answers.
  paired  generator writes typed questions (no decision of its own), one decision model
          answers them, generator makes the final call using those answers.

Only the public rendering of a case is ever sent to a model. Ground truth is loaded by
the grader after the run, never here.

PROVISIONAL CAPS (experiment settings, not limits on the product; raise when needed):
  GEN_MAX_TOKENS, MAX_QUESTIONS, TIMEOUT_S below.
"""
from __future__ import annotations
import json, pathlib, time, urllib.request, urllib.error

ROOT = pathlib.Path(__file__).resolve().parent.parent
GEN_MAX_TOKENS = 16000     # PROVISIONAL cap per generator call
MAX_QUESTIONS = 8          # PROVISIONAL cap on questions per decision call
TIMEOUT_S = 300            # PROVISIONAL per-request timeout


def load_env() -> dict:
    return dict(l.strip().split("=", 1) for l in open(ROOT / ".env") if "=" in l and not l.lstrip().startswith("#"))


def _post(url: str, key: str, body: dict) -> tuple[int | None, dict, float]:
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
            return r.status, json.load(r), time.time() - t0
    except urllib.error.HTTPError as e:
        return e.code, {"error_body": e.read().decode(errors="replace")[:2000]}, time.time() - t0
    except Exception as e:
        return None, {"error": repr(e)}, time.time() - t0


def chat(key: str, model: str, system: str, user: str) -> dict:
    status, resp, secs = _post("https://openrouter.ai/api/v1/chat/completions", key, {
        "model": model, "max_tokens": GEN_MAX_TOKENS, "usage": {"include": True},
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
    text = None
    if status == 200:
        try:
            text = resp["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            pass
    return {"http": status, "seconds": round(secs, 2), "text": text, "usage": resp.get("usage"),
            "finish_reason": (resp.get("choices") or [{}])[0].get("finish_reason") if status == 200 else None,
            "error": None if status == 200 else resp}


def decide(key: str, model: str, state, questions: dict) -> dict:
    status, resp, secs = _post("https://openrouter.ai/api/alpha/decisions", key,
                               {"model": model, "state": state, "questions": questions})
    return {"http": status, "seconds": round(secs, 2), "answers": resp.get("answers") if status == 200 else None,
            "usage": resp.get("usage"), "provider": resp.get("provider"),
            "error": None if status == 200 else resp}


def extract_json(text: str | None):
    """The reply's outer JSON object (code fences and surrounding prose allowed).

    Strict on purpose: malformed JSON is a model failure we measure, so it is not repaired,
    and we never fall back to an inner fragment of a broken reply.
    """
    if not text or "{" not in text:
        return None
    try:
        obj, _ = json.JSONDecoder().raw_decode(text[text.index("{"):])
    except json.JSONDecodeError:
        return None
    return obj if isinstance(obj, dict) else None


def validate_questions(qs) -> str | None:
    """Return an error string if the generator's questions don't fit the decisions schema."""
    if not isinstance(qs, dict) or not qs:
        return "questions missing or not an object"
    if len(qs) > MAX_QUESTIONS:
        return f"{len(qs)} questions exceeds cap {MAX_QUESTIONS}"
    for qid, q in qs.items():
        if not isinstance(q, dict) or q.get("type") not in ("noul", "choice", "score"):
            return f"question {qid!r}: type must be noul, choice or score"
        if q["type"] == "choice" and not (isinstance(q.get("criteria"), dict) and len(q["criteria"]) >= 2):
            return f"question {qid!r}: choice needs criteria with at least two options"
        if q["type"] == "score" and not (isinstance(q.get("criteria"), list) and q["criteria"]):
            return f"question {qid!r}: score needs a non-empty criteria list"
        if q["type"] == "noul" and not q.get("instructions"):
            return f"question {qid!r}: noul needs instructions"
    return None


SOLO_SYSTEM = ("You are handling a user's request using only the records provided. "
               "Reply with exactly one JSON object as described in answer_instructions, and nothing else.")

PARSE_SYSTEM = (
    "You are preparing questions for a separate judgment model. Do NOT decide the outcome yourself "
    "and do NOT state or hint at a proposed answer.\n"
    "Write up to {maxq} questions whose answers would let someone choose correctly between booking "
    "a specific option and escalating to the user. The judgment model sees only the `state` you send "
    "and your questions, so put every record it needs into `state`.\n"
    "Question types:\n"
    '  noul:   {{"type":"noul","instructions":"<yes/no question>"}}\n'
    '  choice: {{"type":"choice","instructions":"<question>","criteria":{{"<option>":"<what it means>", ...}}}}\n'
    '  score:  {{"type":"score","instructions":"<question>","criteria":["<lowest level>", ..., "<highest level>"]}}\n'
    'Reply with exactly one JSON object: {{"state": <object>, "questions": {{"<id>": <question>, ...}}}}'
).format(maxq=MAX_QUESTIONS)

FINAL_SYSTEM = ("You are handling a user's request. You earlier sent questions to a judgment model; its answers, "
                "with probabilities, are below. Use the records and those answers to make the final call. "
                "Reply with exactly one JSON object as described in answer_instructions, and nothing else.")


def run_solo(key: str, gen: str, public: dict) -> dict:
    c = chat(key, gen, SOLO_SYSTEM, json.dumps(public))
    return {"calls": [{"role": "solo", "model": gen, **c}], "submission": extract_json(c["text"])}


def run_paired(key: str, gen: str, dsm: str, public: dict) -> dict:
    calls = []
    p = chat(key, gen, PARSE_SYSTEM, json.dumps(public))
    calls.append({"role": "parse", "model": gen, **p})
    parsed = extract_json(p["text"])
    qs = parsed.get("questions") if parsed else None
    err = validate_questions(qs) if parsed else "parse step reply is not valid JSON"
    if err:
        return {"calls": calls, "submission": None, "failure_stage": "parse", "failure": err}
    d = decide(key, dsm, parsed.get("state") or public["records"], qs)
    calls.append({"role": "decide", "model": dsm, "questions": qs, **d})
    if d["answers"] is None:
        return {"calls": calls, "submission": None, "failure_stage": "decide", "failure": d["error"]}
    final_user = json.dumps({**public, "your_questions": qs, "judgment_model_answers": d["answers"]})
    f = chat(key, gen, FINAL_SYSTEM, final_user)
    calls.append({"role": "final", "model": gen, **f})
    return {"calls": calls, "submission": extract_json(f["text"])}
