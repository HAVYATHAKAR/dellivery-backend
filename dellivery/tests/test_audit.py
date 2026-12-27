"""Regression and adversarial cases from the audit. Fakes and mock transport only."""
from datetime import datetime
import httpx, pytest
from app import nlu
from app.agent import Agent, IST
from app.db import connect
from app.intake import poll
from app.reconcile import confirmed
from app.tms import TMSClient, TMSUnavailable, TMSError, RateLimiter
from tests.test_api import web, ADMIN  # noqa: F401  (fixture)

class Fake:
    def __init__(self, reason="CUSTOMER_NOT_REACHABLE", lose=False):
        self.reason, self.lose, self.writes, self.state = reason, lose, [], {}
    def get_ndr(self, awb): return {"reason_code": self.reason, "preferred_language": "en", "city": "Mumbai"}
    def pincode(self, p): return {"serviceable": p != "999999"}
    def shipment(self, awb): return self.state
    def write(self, *a):
        self.writes.append(a[2])
        if self.lose: raise TMSUnavailable("HTTP 500")
        return {}

def run(t, *turns):
    a = Agent(connect(":memory:"), lambda: datetime(2026, 12, 21, tzinfo=IST))
    c = a.start(t, "AWB1")[0]
    for x in turns: a.handle(t, c, x)
    return a, c

@pytest.mark.parametrize("reason,turns", [
    ("CUSTOMER_REFUSED", ["cancel it", "hmm what", "yes"]),
])
def test_unclear_message_repeats_the_proposal(reason, turns):
    t = Fake(reason); a, c = run(t, *turns[:2])
    last = a.db.execute("SELECT text FROM messages WHERE cid=? ORDER BY id DESC", (c,)).fetchone()[0]
    assert "confirm" in last.lower() and "RTO" in last and t.writes == []

@pytest.mark.parametrize("text", ["okay what time exactly?", "ok let me think", "sure, maybe later", "yes?",
                                  "yesterday nobody came", "ok stop", "ok I don’t know", "Yes, but not tomorrow"])
def test_ambiguous_replies_are_not_consent(text):
    t = Fake(); run(t, "tomorrow evening", text)
    assert t.writes == []

@pytest.mark.parametrize("text", ["not tomorrow", "Yes, but not tomorrow", "kal nahi", "नहीं, कल नहीं"])
def test_rejected_day_is_not_proposed(text):
    t = Fake(); a, c = run(t, "tomorrow evening", text, "yes")
    assert t.writes == []

def test_changed_time_replaces_proposal():
    assert nlu.when("not tomorrow, day after evening") == (2, "evening")
    assert nlu.when("kal nahi parso subah") == (2, "morning")

def test_curly_apostrophe():
    assert nlu.has("stop", "don’t message me") and nlu.has("unrecognized", "I didn’t order this")

@pytest.mark.parametrize("text,outcome", [("I never ordered this", "unrecognized_parcel"),
    ("I want to speak to a human", "human_requested"), ("mujhe customer care se baat karni hai", "human_requested")])
def test_escalation(text, outcome):
    t = Fake(); a, c = run(t, text)
    assert a.get(c)["state"] == "NEEDS_OPS" and a.get(c)["outcome"] == outcome and t.writes == []

def test_unclear_message_is_not_escalated():
    t = Fake(); a, c = run(t, "what is the weather")
    assert a.get(c)["state"] == "AWAITING_DETAILS"

def test_refused_no_still_needs_confirmation():
    t = Fake("CUSTOMER_REFUSED"); a, c = run(t, "no")
    assert a.get(c)["state"] == "AWAITING_CONFIRMATION" and t.writes == []

def test_invalid_pincode_drops_open_proposal():
    t = Fake("ADDRESS_ISSUE")
    a, c = run(t, "flat 4 MG road, near temple, pincode 560038", "pincode 999999", "yes")
    assert t.writes == [] and a.get(c)["state"] == "AWAITING_DETAILS"

def test_sunday_change_drops_open_proposal():
    t = Fake(); a = Agent(connect(":memory:"), lambda: datetime(2026, 12, 26, tzinfo=IST))
    c = a.start(t, "AWB1")[0]
    for x in ["today evening", "tomorrow", "yes"]: a.handle(t, c, x)
    assert t.writes == []

def test_opt_out_and_unknown_apply_across_conversations():
    t = Fake(lose=True); a, c = run(t, "tomorrow evening", "yes")
    other = a.start(t, "AWB1")[0]
    for x in ["tomorrow morning", "yes"]: a.handle(t, other, x)
    assert t.writes == ["reattempt"] and a.get(other)["state"] == "NEEDS_OPS"
    a.handle(t, other, "STOP")
    third = a.start(t, "AWB1")[0]
    assert a.get(third)["state"] == "OPTED_OUT"

@pytest.mark.parametrize("op,shipment,payload,want", [
    ("reattempt", {"next_attempt": {"date": "2026-12-28", "slot": "evening"}}, {"date": "2026-12-28", "slot": "evening"}, True),
    ("reattempt", {"next_attempt": None}, {"date": "2026-12-28", "slot": "evening"}, False),
    ("reattempt", {"next_attempt": "2026-12-28"}, {"date": "2026-12-28", "slot": "evening"}, False),
    ("address", {"address": {"line1": "a", "city": "b", "pincode": "1"}},
     {"line1": "a", "landmark": "new", "city": "b", "pincode": "1"}, False),
    ("payment-mode", {"payment_mode": "COD"}, {"mode": "prepaid"}, False),
    ("opt-out", {"opted_out": True}, {}, True)])
def test_reconcile(op, shipment, payload, want):
    assert confirmed(shipment, op, payload) is want

def client(handler):
    return TMSClient("k", transport=httpx.MockTransport(handler), limiter=RateLimiter(1000), sleep=lambda s: None)

def test_4xx_after_5xx_write_is_unknown_not_failed():
    codes = iter([500, 409])
    with pytest.raises(TMSUnavailable):
        client(lambda r: httpx.Response(next(codes), json={})).write("c", "A", "rto", {})
    with pytest.raises(TMSError):
        client(lambda r: httpx.Response(400, json={})).write("c", "A", "rto", {})

def test_pagination_live_data_field():
    def handler(r):
        p = int(r.url.params["page"])
        return httpx.Response(200, json={"data": [p], "next_page": 2 if p == 1 else None})
    assert list(client(handler).list_ndrs()) == [1, 2]

def test_intake_is_bounded(monkeypatch):
    class Many(Fake):
        def list_ndrs(self): return iter({"awb": f"A{i}"} for i in range(2001))
    monkeypatch.setenv("POLL_BATCH", "5"); monkeypatch.setenv("POLL_MAX_OPEN", "8")
    a = Agent(connect(":memory:"))
    assert [len(poll(a, Many())) for _ in range(3)] == [5, 3, 0]

def test_ops_reconcile_and_resolve(web):
    c, main = web
    main.agent.now = lambda: datetime(2026, 12, 28, 10, tzinfo=IST)
    t = Fake(lose=True)
    cid = main.agent.start(t, "AWB1")[0]; main.clients[cid] = t
    url = f"/api/ops/conversations/{cid}"
    assert c.post(url + "/reconcile").status_code == 401
    for x in ["tomorrow evening", "yes"]: main.agent.handle(t, cid, x)
    assert c.post(url + "/reconcile", headers=ADMIN).json() == {"status": "unknown"}
    t.state = {"next_attempt": {"date": "2026-12-29", "slot": "evening"}}
    assert c.post(url + "/reconcile", headers=ADMIN).json() == {"status": "done"}
    assert main.agent.get(cid)["state"] == "RESOLVED" and t.writes == ["reattempt"]
    assert c.post(url + "/resolve", headers=ADMIN, json={"status": "done"}).status_code == 409
