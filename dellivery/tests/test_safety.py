from datetime import datetime
import httpx, pytest
from app import llm, nlu
from app.agent import Agent, IST
from app.db import connect
from app.tms import TMSUnavailable

class Fake:
    def __init__(self, shipment=None, lose=False):
        self.writes, self.state, self.lose = [], shipment or {}, lose
    def get_ndr(self, awb): return {"reason_code": "CUSTOMER_NOT_REACHABLE", "preferred_language": "en"}
    def shipment(self, awb): return self.state
    def write(self, *a):
        self.writes.append(a[2])
        if self.lose: raise TMSUnavailable("lost")
        return {}

def setup(tms, db=None):
    agent = Agent(db or connect(":memory:"), lambda: datetime(2026, 12, 21, tzinfo=IST))
    return agent, agent.start(tms, "AWB1")[0]

@pytest.mark.parametrize("text", ["ok but not tomorrow", "yes, actually no", "haan lekin baad mein", "हाँ लेकिन बाद में"])
def test_hedged_yes_is_not_consent(text):
    t = Fake(); a, c = setup(t)
    a.handle(t, c, "tomorrow evening"); a.handle(t, c, text)
    assert t.writes == []

@pytest.mark.parametrize("text", ["please stop messaging me", "stop sending messages", "do not call me", "msg mat karo"])
def test_natural_opt_out(text):
    t = Fake(); a, c = setup(t)
    a.handle(t, c, text)
    assert t.writes == ["opt-out"] and a.get(c)["state"] == "OPTED_OUT"

def test_reply_language_follows_customer():
    t = Fake(); a, c = setup(t)
    a.handle(t, c, "நாளை மாலை")
    assert a.get(c)["lang"] == "ta"
    assert nlu.language("kal subah", "en") == "hinglish" and nlu.language("tomorrow", "en") == "en"

def test_lost_write_confirmed_by_read():
    t = Fake({"reattempt": {"date": "2026-12-22", "slot": "evening"}}, lose=True); a, c = setup(t)
    a.handle(t, c, "tomorrow evening"); a.handle(t, c, "yes")
    assert a.get(c)["state"] == "RESOLVED" and t.writes == ["reattempt"]

def test_unconfirmed_write_goes_to_ops_without_resend():
    t = Fake(lose=True); a, c = setup(t)
    a.handle(t, c, "tomorrow evening")
    assert "could not confirm" in a.handle(t, c, "yes")[0]["text"]
    a.handle(t, c, "yes")
    assert a.get(c)["state"] == "NEEDS_OPS" and t.writes == ["reattempt"]

def test_restart_keeps_state(tmp_path):
    t = Fake(); a, c = setup(t, connect(str(tmp_path / "x.db")))
    a.handle(t, c, "tomorrow evening")
    again = Agent(connect(str(tmp_path / "x.db")), a.now)
    again.handle(t, c, "yes")
    assert t.writes == ["reattempt"]

def test_crash_with_pending_action_is_not_resent():
    t = Fake(); a, c = setup(t)
    a.handle(t, c, "tomorrow evening")
    original, t.write = t.write, lambda *x: (_ for _ in ()).throw(KeyboardInterrupt())
    with pytest.raises(KeyboardInterrupt): a.handle(t, c, "yes")
    t.write = original
    a.handle(t, c, "yes")
    assert t.writes == [] and a.get(c)["state"] == "NEEDS_OPS"

def test_llm_cannot_give_consent():
    assert nlu.llm_intent("hmm", lambda s, u: '{"intent":"yes"}') is None

def test_one_reminder_then_ops():
    t = Fake(); a, c = setup(t)
    a.remind_due(after=-1); a.remind_due(after=-1); a.remind_due(after=-1)
    n = a.db.execute("SELECT COUNT(*) FROM events WHERE type='reminder_sent'").fetchone()[0]
    assert n == 1 and a.get(c)["state"] == "NEEDS_OPS"

def test_mask_numbers_and_email():
    out = nlu.mask("call +91 98765 43210 or a@b.com")
    assert "98765" not in out and "a@b.com" not in out


def test_unrecognized_parcel_goes_to_ops_without_write():
    t = Fake()
    a, c = setup(t)

    response = a.handle(
        t,
        c,
        "I don't recognize this parcel. Why am I receiving it?"
    )

    assert "support team" in response[0]["text"].lower()
    assert a.get(c)["state"] == "NEEDS_OPS"
    assert a.get(c)["outcome"] == "unrecognized_parcel"
    assert t.writes == []
