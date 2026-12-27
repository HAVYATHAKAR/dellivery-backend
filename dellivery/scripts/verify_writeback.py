"""ONE controlled reattempt on a FRESH sandbox NDR. You confirm it; the write is sent at most once.

Usage (project folder, .env holds the sandbox TMS_API_KEY):  python -m scripts.verify_writeback
Re-running is safe: once a write was attempted it only reads the shipment again.
Progress and evidence go to writeback_evidence/ (no API key is recorded).
"""
import json, os, re, sys, time, uuid
from datetime import datetime, timedelta
from pathlib import Path
from dotenv import load_dotenv
from app.agent import Agent, IST
from app.db import connect
from app.tms import BASE_URL, TMSClient, TMSError, TMSUnavailable

OLD_AWB = "DLVSFDB13B6F"  # unresolved earlier write: never touch

class OnePost(TMSClient):
    """Reads retry as usual. A POST is sent exactly once and its raw answer is logged."""
    log = None
    def request(self, method, path, **kw):
        if method != "POST": return super().request(method, path, **kw)
        self.limiter.acquire()
        sent = {"at": datetime.now(IST).isoformat(), "path": path, "payload": kw.get("json"),
                "idempotency_key": (kw.get("headers") or {}).get("Idempotency-Key")}
        try:
            r = self.http.request(method, path, **kw)
        except Exception as e:
            self.log({**sent, "error": type(e).__name__})
            raise TMSUnavailable(type(e).__name__)
        self.log({**sent, "status": r.status_code, "body": r.text[:2000]})
        if r.status_code >= 500: raise TMSUnavailable(f"HTTP {r.status_code}")
        if r.status_code >= 400: raise TMSError(r.status_code, r.text)
        try: return r.json()
        except ValueError: raise TMSUnavailable("bad JSON")

def rows(x):
    return x.get("data", x.get("items", [])) if isinstance(x, dict) else []

def verdict(post_status, requested, shipment):
    """PASS / FAIL / UNKNOWN from the read-back. A POST 200 alone never passes."""
    seen = shipment.get("shipment", shipment).get("next_attempt") if shipment else None
    date, slot = (str(seen.get("date", "")), str(seen.get("slot", "")).lower()) if isinstance(seen, dict) else ("", "")
    if requested and (date, slot) == (requested["date"], requested["slot"]):
        return "PASS"
    if post_status and 400 <= post_status < 500:
        return "FAIL"  # definitive: the script sends once, so no earlier attempt could have landed
    readable = re.fullmatch(r"\d{4}-\d{2}-\d{2}", date) and slot in ("morning", "afternoon", "evening")
    return "FAIL" if requested and readable else "UNKNOWN"  # readable but different = contradiction

def main(tms, out: Path, ask=input):
    out.mkdir(exist_ok=True)
    state_file = out / "state.json"
    state = json.loads(state_file.read_text()) if state_file.exists() else {}
    def save(): state_file.write_text(json.dumps(state, indent=2))
    def record(name, value):
        with open(out / "evidence.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps({"step": name, "value": value}, ensure_ascii=False, default=str) + "\n")
    def on_post(v):
        record("post", v)
        if v["path"].endswith("/reattempt"):
            state["post_status"] = v.get("status"); save()
    tms.log = on_post
    def read(awb):
        try:
            return tms.shipment(awb)
        except (TMSError, TMSUnavailable) as e:
            record("read_failed", type(e).__name__)
    def conclude(shipment):
        result = verdict(state.get("post_status"), state.get("requested"), shipment)
        record("verdict", result)
        seen = json.dumps(shipment.get("next_attempt")) if shipment else "shipment could not be read"
        print(f"VERDICT: {result}\nnext_attempt: {seen}\nEvidence: {out}")
        return result

    def find_by_name(name):
        for item in tms.list_ndrs():
            if name in json.dumps(item.get("customer", {})): return item.get("awb")

    if not state.get("awb"):
        if not state.get("name"):
            state["name"] = f"Dellivery QA {uuid.uuid4().hex[:8]}"; save()
            try:
                made = tms.request("POST", "/v1/sandbox/ndr", json={"reason_code": "CUSTOMER_NOT_REACHABLE",
                                   "language": "en", "customer_name": state["name"]})
                state["awb"] = made.get("awb")
            except TMSUnavailable:
                print("Create was unclear; searching the NDR list (slow: rate limited).")
        state["awb"] = state.get("awb") or find_by_name(state["name"])
        save()
        if not state.get("awb"):
            return print(f"No record named {state['name']} found. Nothing else was created. "
                         "Run again to search again; delete state.json only to create a new one.")
    awb = state["awb"]
    if awb == OLD_AWB: return print("Refusing to use the old AWB.")

    if state.get("attempted"):  # read only, never a second POST
        print("Already attempted; reading only.")
        after = read(awb); record("shipment_after", after)
        return conclude(after)
    before = tms.shipment(awb); record("shipment", before)
    record("ndr", tms.get_ndr(awb))
    if before.get("status") != "NDR" or before.get("next_attempt") or before.get("opted_out"):
        return print("Shipment is not a clean fresh NDR; not writing.")

    agent = Agent(connect(str(out / "qa.db")))
    today = agent.now().date()
    offset = next(n for n in (1, 2, 0) if (today + timedelta(days=n)).weekday() != 6)
    words = {0: "today", 1: "tomorrow", 2: "day after tomorrow"}[offset]
    cid = agent.start(tms, awb)[0]
    print(agent.handle(tms, cid, f"{words} evening")[0]["text"])
    if ask(f"AWB {awb}. Type yes to send ONE reattempt: ").strip().lower() != "yes":
        return print("Not sent.")
    data = json.loads(agent.get(cid)["data"])
    state["requested"] = {"date": data["date"], "slot": data["slot"]}
    state["attempted"] = True; save()  # saved first, so a crash cannot lead to a second send
    reply = agent.handle(tms, cid, "yes")[0]["text"]
    for wait in (0, 30, 60):  # state may propagate late; GET only
        time.sleep(wait)
        after = read(awb); record("shipment_after", after)
        if after and after.get("next_attempt"): break
    record("agent_reply", reply)
    return conclude(after)

if __name__ == "__main__":
    load_dotenv()
    if not os.getenv("TMS_API_KEY"): sys.exit("TMS_API_KEY is not set")
    result = main(OnePost(os.environ["TMS_API_KEY"], base_url=os.getenv("TMS_BASE_URL") or BASE_URL), Path("writeback_evidence"))
    sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}.get(result, 3))
