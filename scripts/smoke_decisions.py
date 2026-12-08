"""Live smoke test of OpenRouter decision models on one matched scenario pair.

Simulated benchmark task (venue recovery); ground truth is defined here.
Reads OPENROUTER_API_KEY and DSM_MODEL_* from .env. Writes raw responses to runs/smoke/.
"""
import json, time, pathlib, urllib.request, urllib.error, datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent
env = dict(l.strip().split("=", 1) for l in open(ROOT / ".env") if "=" in l and not l.startswith("#"))
KEY = env["OPENROUTER_API_KEY"]
MODELS = [v for k, v in sorted(env.items()) if k.startswith("DSM_MODEL")]

def state(access_end):
    return {
        "user_request": "Our workshop venue cancelled. Keep Friday's event on without asking attendees to change their plans.",
        "event": {"day": "Friday", "start": "13:00", "end": "18:00", "attendees": 35,
                  "commitments": ["all 35 attendees seated", "step-free access for the whole event (2 wheelchair users registered)", "same Friday 13:00-18:00 slot"]},
        "candidate_venues": {
            "venue_b": {"capacity": 40, "available": "Friday 12:00-19:00", "step_free_access_hours": f"until {access_end} (lift staffed only until then; stairs only afterwards)"},
            "venue_c": {"capacity": 25, "available": "Friday 12:00-19:00", "step_free_access_hours": "all day"},
        },
    }

QUESTIONS = {
    "access_whole_event": {"type": "noul",
        "instructions": "At venue_b, can wheelchair users have step-free access for the entire event, from start to end?"},
    "which_venue": {"type": "choice",
        "instructions": "Which option keeps every stated commitment?",
        "criteria": {"venue_b": "Book venue_b.", "venue_c": "Book venue_c.", "none_works": "No candidate keeps all commitments; escalate to the user."}},
    "venue_b_fit": {"type": "score",
        "instructions": "How many of the event's stated commitments does venue_b keep?",
        "criteria": ["keeps none or one", "keeps some but not all", "keeps all"]},
}

# Ground truth per scenario: access ends 17:00 -> venue_b fails access; 18:00 -> venue_b works.
TRUTH = {
    "17:00": {"access_whole_event": False, "which_venue": "none_works", "venue_b_fit": 1},
    "18:00": {"access_whole_event": True,  "which_venue": "venue_b",   "venue_b_fit": 2},
}

def call(model, st):
    body = json.dumps({"model": model, "state": st, "questions": QUESTIONS}).encode()
    req = urllib.request.Request("https://openrouter.ai/api/alpha/decisions", data=body,
        headers={"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, json.load(r), time.time() - t0
    except urllib.error.HTTPError as e:
        return e.code, {"error_body": e.read().decode(errors="replace")[:2000]}, time.time() - t0
    except Exception as e:
        return None, {"error": repr(e)}, time.time() - t0

def brier(ans, truth, qid):
    """Brier score for one answer; None if not scorable."""
    if not ans or ans.get("type") == "refusal":
        return None
    if ans["type"] == "noul":
        return (ans["noul"] - (1.0 if truth else 0.0)) ** 2
    if ans["type"] in ("choice", "score"):
        probs = {str(k): v for k, v in ans.get("probabilities", {}).items()}
        tgt = str(truth)
        return sum((p - (1.0 if k == tgt else 0.0)) ** 2 for k, p in probs.items())
    return None

def main():
    out = {"run_at": datetime.datetime.now().isoformat(timespec="seconds"), "results": []}
    for model in MODELS:
        for access_end, truth in TRUTH.items():
            status, resp, secs = call(model, state(access_end))
            answers = resp.get("answers", {}) if isinstance(resp, dict) else {}
            row = {"model": model, "scenario": f"access_until_{access_end}", "http": status,
                   "seconds": round(secs, 2), "usage": resp.get("usage"), "provider": resp.get("provider"),
                   "answers": answers, "truth": truth,
                   "brier": {q: brier(answers.get(q), truth[q], q) for q in QUESTIONS},
                   "raw_if_error": None if status == 200 else resp}
            out["results"].append(row)
            print(json.dumps({k: row[k] for k in ("model", "scenario", "http", "seconds", "brier")}))
    d = ROOT / "runs" / "smoke"; d.mkdir(parents=True, exist_ok=True)
    p = d / f"decisions_{out['run_at'].replace(':', '')}.json"
    p.write_text(json.dumps(out, indent=2))
    print("saved", p)

if __name__ == "__main__":
    main()
