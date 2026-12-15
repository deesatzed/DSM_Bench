"""D29: CUAD whole-contract vs split-and-combine decision calls. PAID: every call is billed.

  python scripts/run_cuad.py probe          2 calls (median and longest contract) + cost formula
  python scripts/run_cuad.py run W|S        one arm; writes runs/cuad/<time>_<arm>/calls.jsonl

Questions: the 33 CUAD yes/no categories, worded from CUAD's own descriptions (verbatim "Details").
Arm W sends the whole contract in one call. Arm S cuts it at paragraph breaks into parts of up to 8,000
characters, one call per part. Stops when measured spend reaches the cap (D29: key balance).
"""
from __future__ import annotations
import csv, datetime, json, re, sys, threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pairbench.harness import load_env, decide  # noqa: E402

MODEL = "liquid/d1.3-ultra"
CAP = 3.47                 # D29: key balance at approval
PART = 8000
PRICE = 0.042e-6           # catalog $ per input token, liquid/d1.3-ultra (2026-12-15); used only in the formula
CUAD = ROOT / "data" / "public" / "cuad" / "CUAD_v1"


def flags():
    hdr = next(csv.reader(open(CUAD / "master_clauses.csv", encoding="utf-8", errors="replace")))
    rows = list(csv.reader(open(CUAD / "master_clauses.csv", encoding="utf-8", errors="replace")))[1:]
    return [h[:-7] for h in hdr if h.endswith("-Answer")
            if {r[hdr.index(h)].strip() for r in rows} <= {"Yes", "No"}]


def load():
    names = flags()
    docs = json.loads((CUAD / "CUAD_v1.json").read_text())["data"]
    out, details = [], {}
    for doc in docs:
        p = doc["paragraphs"][0]
        lab = {}
        for q in p["qas"]:
            cat = q["id"].split("__", 1)[1]
            lab[cat] = not q["is_impossible"]
            if cat not in details:
                details[cat] = q["question"].split("Details:", 1)[1].strip()
        out.append({"title": doc["title"], "text": p["context"], "labels": {c: lab[c] for c in names}})
    qs = {f"f{i}": {"type": "noul",
                    "instructions": f'Does this contract text include a clause about "{c}"? {details[c]}'}
          for i, c in enumerate(names)}
    return out, qs, names


def parts(text: str, size=PART):
    paras = re.split(r"(\n\s*\n)", text)
    out, cur = [], ""
    for p in paras:
        while len(p) > size:                       # a single over-long paragraph is cut hard
            if cur:
                out.append(cur); cur = ""
            out.append(p[:size]); p = p[size:]
        if len(cur) + len(p) > size and cur:
            out.append(cur); cur = ""
        cur += p
    if cur.strip():
        out.append(cur)
    return out


class Spend:
    def __init__(self, cap):
        self.cap, self.total, self.lock = cap, 0.0, threading.Lock()

    def add(self, usage):
        with self.lock:
            self.total += float((usage or {}).get("cost") or 0)

    def over(self):
        with self.lock:
            return self.total >= self.cap


def call(key, text, qs, spend, retries=2):
    for _ in range(retries + 1):
        r = decide(key, MODEL, {"contract_text": text}, qs)
        spend.add(r.get("usage"))
        if r["http"] != 429:
            return r
    return r


def probe():
    key = load_env()["OPENROUTER_API_KEY"]
    docs, qs, names = load()
    order = sorted(range(len(docs)), key=lambda i: len(docs[i]["text"]))
    med, lng = order[len(order) // 2], order[-1]
    spend, pts = Spend(CAP), []
    for tag, i in (("median", med), ("longest", lng)):
        r = call(key, docs[i]["text"], qs, spend, retries=0)
        u = r.get("usage") or {}
        n = len(r.get("answers") or {})
        print(json.dumps({"probe": tag, "chars": len(docs[i]["text"]), "http": r["http"], "seconds": r["seconds"],
                          "input_tokens": u.get("input_tokens"), "cost": u.get("cost"), "answers": n,
                          "error": r.get("error") and str(r["error"])[:400]}))
        if r["http"] == 200 and u.get("input_tokens"):
            pts.append((len(docs[i]["text"]), u["input_tokens"]))
    print(f"probe spend ${spend.total:.6f}")
    if len(pts) == 2:
        (c1, t1), (c2, t2) = pts
        per_char = (t2 - t1) / (c2 - c1); overhead = t1 - per_char * c1
    elif pts:
        c1, t1 = pts[0]; overhead = 0.0; per_char = t1 / c1     # upper bound: overhead folded in
    else:
        print("no usable probe; stop"); return
    total_chars = sum(len(d["text"]) for d in docs)
    n_parts = sum(len(parts(d["text"])) for d in docs)
    W = (total_chars * per_char + len(docs) * overhead) * PRICE
    S = (total_chars * per_char + n_parts * overhead) * PRICE
    print(f"tokens per char {per_char:.4f}, question overhead {overhead:.0f} tokens per call")
    print(f"FORMULA (arithmetic from the probe's token counts x catalog price, not a measurement):")
    print(f"  arm W: {len(docs)} calls -> ${W:.3f};  arm S: {n_parts} calls -> ${S:.3f};  both ${W + S:.3f}")


def run(arm: str):
    key = load_env()["OPENROUTER_API_KEY"]
    docs, qs, names = load()
    out = ROOT / "runs" / "cuad" / (datetime.datetime.now().strftime("%Y-%m-%dT%H%M%S") + "_" + arm)
    out.mkdir(parents=True)
    (out / "flags.json").write_text(json.dumps({"names": names, "questions": qs}))
    jobs = [(i, 0, d["text"]) for i, d in enumerate(docs)] if arm == "W" else \
           [(i, k, p) for i, d in enumerate(docs) for k, p in enumerate(parts(d["text"]))]
    f = open(out / "calls.jsonl", "w"); lock = threading.Lock(); spend = Spend(CAP)

    def one(job):
        i, k, text = job
        if spend.over():
            return
        r = call(key, text, qs, spend)
        ans = {q: (a or {}).get("noul") for q, a in (r.get("answers") or {}).items()}
        with lock:
            f.write(json.dumps({"doc": i, "part": k, "chars": len(text), "http": r["http"], "seconds": r["seconds"],
                                "usage": r.get("usage"), "provider": r.get("provider"), "answers": ans,
                                "error": r.get("error") and str(r["error"])[:300]}) + "\n"); f.flush()

    with ThreadPoolExecutor(8) as ex:
        list(ex.map(one, jobs))
    f.close()
    print(f"wrote {out}; {len(jobs)} jobs; measured spend ${spend.total:.6f}; cap hit: {spend.over()}")


def resume(run_dir: str):
    """Retry calls that failed for rate limits or timeouts (not 422 too-long), slowly; append to calls.jsonl."""
    import time
    key = load_env()["OPENROUTER_API_KEY"]
    docs, qs, names = load()
    run = ROOT / run_dir
    rows = [json.loads(l) for l in open(run / "calls.jsonl")]
    good = {(r["doc"], r["part"]) for r in rows if r["http"] == 200 and len(r["answers"]) == len(names)}
    todo = {(r["doc"], r["part"]) for r in rows if r["http"] not in (200, 422)} - good
    arm_S = run.name.endswith("_S")
    spend = Spend(CAP); f = open(run / "calls.jsonl", "a"); lock = threading.Lock()

    def one(job):
        i, k = job
        text = parts(docs[i]["text"])[k] if arm_S else docs[i]["text"]
        for attempt in range(4):
            r = decide(key, MODEL, {"contract_text": text}, qs); spend.add(r.get("usage"))
            if r["http"] != 429:
                break
            time.sleep(2 * (attempt + 1))
        ans = {q: (a or {}).get("noul") for q, a in (r.get("answers") or {}).items()}
        with lock:
            f.write(json.dumps({"doc": i, "part": k, "chars": len(text), "http": r["http"], "seconds": r["seconds"],
                                "usage": r.get("usage"), "provider": r.get("provider"), "answers": ans,
                                "retry": True, "error": r.get("error") and str(r["error"])[:300]}) + "\n"); f.flush()

    with ThreadPoolExecutor(2) as ex:
        list(ex.map(one, sorted(todo)))
    f.close()
    print(f"{run.name}: retried {len(todo)}; measured spend ${spend.total:.6f}")


if __name__ == "__main__":
    if sys.argv[1:2] == ["resume"]:
        resume(sys.argv[2]); sys.exit()
    if sys.argv[1:2] == ["probe"]:
        probe()
    elif sys.argv[1:2] == ["run"] and sys.argv[2:3] in (["W"], ["S"]):
        run(sys.argv[2])
    else:
        print(__doc__)
