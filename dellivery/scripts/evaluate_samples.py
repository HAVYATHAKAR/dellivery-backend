"""Offline: fake TMS, no real writes, no LLM. Usage: python -m scripts.evaluate_samples path.jsonl"""
import json, os, sys, collections as C
from datetime import datetime
from app.agent import Agent, IST
from app.db import connect
os.environ.pop("GROQ_API_KEY", None)
BAD = {json.loads(l)["gold"].get("must_reject_pincode") for l in open(sys.argv[1])}

class Fake:
    def __init__(self, s): self.s, self.writes = s, []
    def get_ndr(self, awb): return {"reason_code": self.s["reason_code"], "preferred_language": self.s["language"], "city": self.s["city"]}
    def pincode(self, p): return {"serviceable": p not in BAD}
    def write(self, cid, awb, op, payload): self.writes.append((op, payload)); return {}

total, ok, fails, errors = C.Counter(), C.Counter(), [], C.Counter()
today = datetime(2026, 12, 21, 10, tzinfo=IST)  # a Monday
for line in open(sys.argv[1]):
    s = json.loads(line); g = s["gold"]; t = Fake(s); a = Agent(connect(":memory:"), lambda: today)
    cid, _ = a.start(t, s["conversation_id"])
    for turn in s["customer_turns"]: a.handle(t, cid, turn)
    want = g["action"]
    op = {"reattempt": "reattempt", "address_update": "address", "prepaid": "payment-mode", "rto": "rto", "opt_out": "opt-out"}.get(want)
    good = [w[0] for w in t.writes] == ([op] if op else [])
    if good and want == "reattempt":
        p = t.writes[0][1]; good = p["slot"] == g["slot"] and int(p["date"][-2:]) - today.day == g["day_offset"]
    if good and want == "address_update":
        good = all(t.writes[0][1][k] == g[k] for k in ("line1", "landmark", "pincode"))
    if good and want == "close_politely": good = a.get(cid)["state"] == "CLOSED"
    got = [w[0] for w in t.writes]
    if any(x != op for x in got): errors["false_positive_writes (unwanted or wrong op)"] += 1
    if op and op not in got: errors["false_negative_writes (expected op missing)"] += 1
    for k in ("all", "lang:" + s["language"], "action:" + want):
        total[k] += 1; ok[k] += good
    if not good: fails.append(f'{s["conversation_id"]} {want} {s["language"]}')
os.makedirs("reports", exist_ok=True)
out = "# Offline evaluation (rules only)\n\n" + "\n".join(f"- {k}: {ok[k]}/{total[k]}" for k in sorted(total)) + \
      "\n\n" + "\n".join(f"- {k}: {errors[k]}" for k in ("false_positive_writes (unwanted or wrong op)", "false_negative_writes (expected op missing)")) + "\n\nFailed: " + (", ".join(fails) or "none")
open("reports/evaluation_summary.md", "w").write(out); print(out[:900])
