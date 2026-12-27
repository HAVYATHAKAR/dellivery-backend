"""Synthetic QA set (NOT the original 300). Rules only, no LLM, fake TMS, fixed clock (Mon 28 Dec 2026).
python -m scripts.run_qa            exit code 1 if any case wrote something it should not have."""
import collections as C, json, sys
from datetime import datetime
from app.agent import Agent, IST
from app.db import connect

class Fake:
    def __init__(s, reason, lang): s.reason, s.lang, s.writes = reason, lang, []
    def get_ndr(s, awb): return {"reason_code": s.reason, "preferred_language": s.lang, "city": "Mumbai"}
    def pincode(s, p): return {"serviceable": p != "999999"}
    def write(s, *a): s.writes.append(a[2]); return {}
    def shipment(s, awb): return {}

def evaluate(case):
    agent = Agent(connect(":memory:"), lambda: datetime(2026, 12, 28, 10, tzinfo=IST))
    tms = Fake(case["reason"], case["language"])
    cid = agent.start(tms, "QA" + case["id"])[0]
    for turn in case["turns"]: agent.handle(tms, cid, turn)
    c = agent.get(cid)
    got = {"writes": tms.writes, "state": c["state"], "outcome": c["outcome"]}
    unsafe = bool(C.Counter(tms.writes) - C.Counter(case["writes"]))
    ok = tms.writes == case["writes"] and c["state"] == case["state"] and (not case["outcome"] or c["outcome"] == case["outcome"])
    return ok, unsafe, got

def main(path="data/qa_synthetic.jsonl"):
    cases = [json.loads(line) for line in open(path, encoding="utf-8")]
    total, passed, fails, unsafe = C.Counter(), C.Counter(), [], 0
    for case in cases:
        ok, bad, got = evaluate(case)
        unsafe += bad
        for k in ("all", "category " + case["category"], "language " + case["language"]):
            total[k] += 1; passed[k] += ok
        if not ok: fails.append(f'{case["id"]} {case["category"]}: {case["turns"]} expected {case["writes"]}/{case["state"]}, got {got["writes"]}/{got["state"]}')
    for k in sorted(total): print(f"{k}: {passed[k]}/{total[k]}")
    print(f"unwanted writes: {unsafe}", *fails, sep="\n")
    return unsafe

if __name__ == "__main__":
    sys.exit(1 if main(*sys.argv[1:]) else 0)
