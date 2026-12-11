"""Apply selection rule D15 to a screen result and print the panel (one model id per line).

Rule: passed the harness screen; listed within `days` of `date`; not a "~" alias; output price at most
`cap` $/M tokens; one model per company (id prefix), the most recently listed. No hand edits.
Usage: python3 scripts/select_panel.py <models.json> <screen.jsonl> <YYYY-MM-DD> [days=90] [cap=0.60]
"""
import datetime, json, sys
models_file, screen_file, date = sys.argv[1:4]
days = int(sys.argv[4]) if len(sys.argv) > 4 else 90
cap = float(sys.argv[5]) if len(sys.argv) > 5 else 0.60
listed = {m["id"]: m.get("created") for m in json.load(open(models_file))}
cut = datetime.date.fromisoformat(date) - datetime.timedelta(days=days)
best = {}
for line in open(screen_file):
    r = json.loads(line)
    m = r["model"]
    if not r.get("pass") or m.startswith("~") or r["price_out"] > cap or not listed.get(m):
        continue
    d = datetime.date.fromtimestamp(listed[m])
    company = m.split("/")[0]
    if d >= cut and (company not in best or d > best[company][1]):
        best[company] = (m, d)
for m, d in sorted(best.values(), key=lambda x: x[0]):
    print(m)
