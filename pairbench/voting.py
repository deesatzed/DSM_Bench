"""Shared helpers for majority-vote analysis (D22, D23)."""
import json, pathlib
from pairbench.recovery.world import Case

ROOT = pathlib.Path(__file__).resolve().parent.parent


def vote_key(x):
    if not isinstance(x, dict):
        return ("invalid",)
    if x.get("action") == "escalate":
        return ("escalate",)
    a = x.get("addons")
    return ("book", str(x.get("venue")), tuple(sorted(map(str, a))) if isinstance(a, list) else str(a))


def load_raw(files, case_set, keep):
    """(gen, pid, role, sample) -> submission, from sweep or trial raw files; refused calls dropped."""
    out = {}
    for f in files:
        for line in open(f):
            o = json.loads(line)
            j = o["job"]
            if len(j) == 5:                           # trial job: (gen, pid, role, kind, sample)
                if j[3] != "solo":
                    continue
                j = [j[0], j[1], j[2], j[4]]
            g, pid, r, s = j
            if keep(g, pid) and all(c.get("http") == 200 for c in o["calls"]):
                out[(g, pid, r, s)] = o["submission"]
    C = ROOT / "cases" / case_set
    pairs = {p["pair_id"]: p for p in json.loads((C / "pairs.json").read_text())}
    truth = {}
    for (g, pid, r, s) in out:
        if (pid, r) not in truth:
            truth[(pid, r)] = Case.from_dict(json.loads((C / "truth" / f"{pairs[pid][r]}.json").read_text())["case"])
    return out, truth
