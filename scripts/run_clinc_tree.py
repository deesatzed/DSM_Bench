"""D27: decision-model tree on CLINC150 (DESIGN_TREES.md, Stage 1). PAID: every call is billed.

  python scripts/run_clinc_tree.py probe        2 calls: does a choice question take 11 and 16 options?
  python scripts/run_clinc_tree.py run [split]  the 550-query run; 'split' if the probe showed 16 fails

Tree (fixed, mechanical prompts built from label names only):
  fork 1  which of 10 domains, or "none of these"        (choice, 11 options)
  fork 2  which of the domain's 15 intents               (choice, 15 options; or 2 x 8 when split)
Fork 2 is asked for the top 2 non-"none" domains of fork 1, so the analysis can score both
the top-branch walk and the top-2 walk from one run.
Stops when measured spend reaches the cap (D27: key balance measured before the run).
Writes runs/clinc_tree/<time>/calls.jsonl (every call, with seconds, usage, cost, provider).
"""
from __future__ import annotations
import datetime, json, random, sys, threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pairbench.harness import load_env, decide  # noqa: E402

MODEL = "liquid/d1.3-ultra"         # owner pick, D27
CAP = 3.504                          # D27: key balance measured 2026-12-15 before the run
DATA = ROOT / "data" / "public" / "clinc150"
NONE = "none_of_these"


def human(label: str) -> str:
    return label.replace("_", " ")


def load():
    d = json.loads((DATA / "data_full.json").read_text())
    dom = json.loads((DATA / "domains.json").read_text())
    return d, dom


def sample(d, dom, seed=0):
    rng = random.Random(seed)
    by = {}
    for t, y in d["test"]:
        by.setdefault(y, []).append(t)
    out = []
    for y in sorted(by):
        out += [(t, y) for t in rng.sample(by[y], 3)]
    out += [(t, "oos") for t, _ in rng.sample(d["oos_test"], 100)]
    return out


def fork1(dom):
    crit = {k: f"{human(k)}: requests such as " + ", ".join(human(i) for i in v) for k, v in dom.items()}
    crit[NONE] = "None of these service areas fits the message."
    return {"type": "choice", "criteria": crit,
            "instructions": "Which service area does this customer message belong to?"}


def fork2(domain, intents):
    return {"type": "choice", "criteria": {i: human(i) for i in intents},
            "instructions": f"Within the {human(domain)} service area, what is this customer asking for?"}


def state(text):
    return {"customer_message": text}


class Spend:
    def __init__(self, cap):
        self.cap, self.total, self.lock = cap, 0.0, threading.Lock()

    def add(self, usage):
        with self.lock:
            self.total += float((usage or {}).get("cost") or 0)

    def over(self):
        with self.lock:
            return self.total >= self.cap


def call(key, q, text, spend, retries=2):
    for _ in range(retries + 1):
        r = decide(key, MODEL, state(text), {"q": q})
        spend.add(r.get("usage"))
        if r["http"] != 429:
            return r
    return r


def probe():
    env = load_env(); key = env["OPENROUTER_API_KEY"]
    d, dom = load()
    text = d["val"][0][0]          # a validation query, not from the test sample
    spend = Spend(CAP)
    q11 = fork1(dom)
    big = list(dom["banking"]) + [NONE]
    q16 = {"type": "choice", "instructions": "What is this customer asking for?",
           "criteria": {i: human(i) for i in big}}
    for name, q in (("11 options", q11), ("16 options", q16)):
        r = call(key, q, text, spend, retries=0)
        a = (r.get("answers") or {}).get("q")
        print(json.dumps({"probe": name, "http": r["http"], "seconds": r["seconds"],
                          "cost": (r.get("usage") or {}).get("cost"), "provider": r.get("provider"),
                          "n_probs": len((a or {}).get("probabilities") or {}),
                          "error": (r.get("error") or {}) and str(r["error"])[:300]}))
    print(f"probe spend ${spend.total:.6f}")


def run(split=False):
    env = load_env(); key = env["OPENROUTER_API_KEY"]
    d, dom = load()
    items = sample(d, dom)
    out = ROOT / "runs" / "clinc_tree" / datetime.datetime.now().strftime("%Y-%m-%dT%H%M%S")
    out.mkdir(parents=True)
    (out / "sample.json").write_text(json.dumps(items))
    f = open(out / "calls.jsonl", "w"); flock = threading.Lock()
    spend = Spend(CAP); q1 = fork1(dom)

    def log(row):
        with flock:
            f.write(json.dumps(row) + "\n"); f.flush()

    def one(idx):
        text, y = items[idx]
        if spend.over():
            return
        r = call(key, q1, text, spend)
        a = (r.get("answers") or {}).get("q") or {}
        log({"i": idx, "fork": 1, "truth": y, "http": r["http"], "seconds": r["seconds"],
             "usage": r.get("usage"), "provider": r.get("provider"), "answer": a,
             "error": r.get("error") and str(r["error"])[:300]})
        probs = a.get("probabilities") or {}
        doms = [k for k in sorted(probs, key=probs.get, reverse=True) if k != NONE][:2]
        for k in doms:
            if spend.over():
                return
            intents = dom[k]
            parts = [intents] if not split else [intents[:8], intents[8:]]
            for pi, part in enumerate(parts):
                r = call(key, fork2(k, part), text, spend)
                log({"i": idx, "fork": 2, "domain": k, "part": pi, "truth": y, "http": r["http"],
                     "seconds": r["seconds"], "usage": r.get("usage"), "provider": r.get("provider"),
                     "answer": (r.get("answers") or {}).get("q") or {},
                     "error": r.get("error") and str(r["error"])[:300]})

    with ThreadPoolExecutor(8) as ex:
        list(ex.map(one, range(len(items))))
    f.close()
    print(f"wrote {out}; measured spend ${spend.total:.6f}; cap hit: {spend.over()}")


def flat_q(dom):
    crit = {i: human(i) for v in dom.values() for i in v}
    crit[NONE] = "None of these: the request fits no listed type."
    return {"type": "choice", "criteria": crit, "instructions": "What is this customer asking for?"}


def flat(sample_from: str, probe_only=False):
    """D28: one call per query, choosing among all 150 intents + none of these."""
    env = load_env(); key = env["OPENROUTER_API_KEY"]
    d, dom = load(); q = flat_q(dom); spend = Spend(CAP)
    r = call(key, q, d["val"][0][0], spend, retries=0)          # probe on a validation query
    a = (r.get("answers") or {}).get("q") or {}
    print(json.dumps({"probe": f"{len(q['criteria'])} options", "http": r["http"], "seconds": r["seconds"],
                      "usage": r.get("usage"), "n_probs": len(a.get("probabilities") or {}),
                      "error": r.get("error") and str(r["error"])[:300]}))
    if probe_only or r["http"] != 200 or len(a.get("probabilities") or {}) != len(q["criteria"]):
        print("stopping after probe"); return
    items = json.loads((ROOT / sample_from / "sample.json").read_text())
    out = ROOT / "runs" / "clinc_flat" / datetime.datetime.now().strftime("%Y-%m-%dT%H%M%S")
    out.mkdir(parents=True); (out / "sample.json").write_text(json.dumps(items))
    f = open(out / "calls.jsonl", "w"); flock = threading.Lock()

    def one(idx):
        if spend.over():
            return
        text, y = items[idx]
        r = call(key, q, text, spend)
        with flock:
            f.write(json.dumps({"i": idx, "fork": 0, "truth": y, "http": r["http"], "seconds": r["seconds"],
                                "usage": r.get("usage"), "provider": r.get("provider"),
                                "answer": (r.get("answers") or {}).get("q") or {},
                                "error": r.get("error") and str(r["error"])[:300]}) + "\n"); f.flush()

    with ThreadPoolExecutor(8) as ex:
        list(ex.map(one, range(len(items))))
    f.close()
    print(f"wrote {out}; measured spend ${spend.total:.6f} (incl. probe); cap hit: {spend.over()}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "probe":
        probe()
    elif cmd == "flat":
        flat("runs/clinc_tree/2026-12-15T065111")
    elif cmd == "run":
        run(split="split" in sys.argv[2:])
    else:
        print(__doc__)
