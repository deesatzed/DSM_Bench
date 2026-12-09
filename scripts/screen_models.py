"""Model screening unit test: can a generator work in our harness at all?

Each model answers one matched pair (2 calls, solo). Tests per model:
  U1 reachable   both calls HTTP 200
  U2 format      both replies parse to a valid answer object (book with venue, or escalate)
  U3 finishes    no reply cut off at the provisional token cap
  pass = U1 and U2 and U3.  Pair correctness is recorded as information, not a pass condition.
Models run cheapest first (output price, then input price); the run stops once reported cost
reaches --max-cost.

Usage: python3 scripts/screen_models.py <models.json> <case_set> <pair_id> [--max-cost X] [--max-out-price P]
  models.json: an OpenRouter /api/v1/models dump. Variants with ':' (batch, tee, free) and
  openrouter/* routers are skipped. P = maximum $ per million tokens, input and output (default 5).
"""
import json, pathlib, sys, datetime, concurrent.futures as cf
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from pairbench.harness import load_env, run_solo
from pairbench.pool import paid_pool
from pairbench.recovery.world import Case
from pairbench.recovery.grader import grade

ROOT = pathlib.Path(__file__).resolve().parent.parent
args = sys.argv[1:]
opt = lambda name, d: (lambda i: (float(args.pop(i + 1)), args.pop(i))[0])(args.index(name)) if name in args else d
max_cost, max_price = opt("--max-cost", None), opt("--max-out-price", 5.0)
models_file, case_set, pair_id = args
KEY = load_env()["OPENROUTER_API_KEY"]

models = []
for m in json.loads(pathlib.Path(models_file).read_text()):
    p = m.get("pricing") or {}
    try:
        pin, pout = float(p["prompt"]) * 1e6, float(p["completion"]) * 1e6
    except (KeyError, TypeError, ValueError):
        continue
    if ":" in m["id"] or m["id"].startswith("openrouter/") or pin > max_price or pout > max_price or pin < 0 or pout < 0:
        continue
    models.append((pout, pin, m["id"]))
models.sort()
CASES = ROOT / "cases" / case_set
pair = next(p for p in json.loads((CASES / "pairs.json").read_text()) if p["pair_id"] == pair_id)
public = {r: json.loads((CASES / "public" / f"{pair[r]}.json").read_text()) for r in ("workable_case", "escalate_case")}
truth = {r: Case.from_dict(json.loads((CASES / "truth" / f"{pair[r]}.json").read_text())["case"]) for r in public}
stamp = datetime.datetime.now().strftime("%Y-%m-%dT%H%M%S")
outdir = ROOT / "runs" / "screen" / stamp; outdir.mkdir(parents=True, exist_ok=True)
rawdir = ROOT / "runs" / "raw"; rawdir.mkdir(parents=True, exist_ok=True)
print(f"{len(models)} models x 2 calls on {case_set}/{pair_id}; max cost {max_cost}", flush=True)


def work(job):
    model, role = job
    return job, run_solo(KEY, model, public[role])


calls, spent, stopped = {}, 0.0, False
jobs = [(m, r) for _, _, m in models for r in ("workable_case", "escalate_case")]
with paid_pool(16) as ex, open(rawdir / f"screen_{stamp}.jsonl", "w") as raw:
    futs = [ex.submit(work, j) for j in jobs]
    for fut in cf.as_completed(futs):
        if fut.cancelled():
            continue
        (model, role), out = fut.result()
        raw.write(json.dumps({"model": model, "role": role, **out}) + "\n")
        c = out["calls"][0]; u = c.get("usage") or {}
        spent += u.get("cost", 0) or 0
        g = grade(truth[role], out["submission"]) if c["http"] == 200 else None
        calls[(model, role)] = {"http": c["http"], "finish": c.get("finish_reason"), "seconds": c["seconds"],
                                "cost": u.get("cost", 0) or 0, "tokens_in": u.get("prompt_tokens", 0),
                                "tokens_out": u.get("completion_tokens", 0),
                                "outcome": g["outcome"] if g else None, "correct": bool(g and g["correct"]),
                                "error": None if c["http"] == 200 else str(c.get("error"))[:300]}
        if "Key limit exceeded" in json.dumps(c.get("error")) or (max_cost is not None and spent >= max_cost):
            if not stopped:
                stopped = True
                print(f"STOPPING at reported cost {spent:.3f}", flush=True)
                for f in futs:
                    f.cancel()

rows = []
for pout, pin, m in models:
    cs = [calls.get((m, r)) for r in ("workable_case", "escalate_case")]
    if any(c is None for c in cs):
        rows.append({"model": m, "price_in": pin, "price_out": pout, "tested": False})
        continue
    u1 = all(c["http"] == 200 for c in cs)
    u2 = u1 and all(c["outcome"] != "invalid_submission" for c in cs)
    u3 = u1 and all(c["finish"] != "length" for c in cs)
    rows.append({"model": m, "price_in": pin, "price_out": pout, "tested": True, "U1_reachable": u1,
                 "U2_format": u2, "U3_finishes": u3, "pass": u1 and u2 and u3,
                 "pair_correct": all(c["correct"] for c in cs),
                 "outcomes": [c["outcome"] for c in cs], "finish": [c["finish"] for c in cs],
                 "cost": sum(c["cost"] for c in cs), "tokens_out": sum(c["tokens_out"] for c in cs),
                 "seconds": max(c["seconds"] for c in cs), "errors": [c["error"] for c in cs if c["error"]]})
(outdir / "screen.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
t = [r for r in rows if r["tested"]]
print(f"saved {outdir / 'screen.jsonl'}: {len(t)} of {len(rows)} models tested; pass {sum(r['pass'] for r in t)}; "
      f"pair correct {sum(r['pair_correct'] for r in t)}; reported cost {spent:.3f}")
