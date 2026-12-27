import pytest
from app import nlu
from tests.test_audit import Fake, run

BAD = ["sure, like you delivered last time", "ok whatever", "haan haan bilkul, pichli baar jaisa",
       "yeah right", "ok fine whatever", "sure if you actually come", "yes if I am home", "ok I guess",
       "yes?", "hmm ok", "ok let me check", "yes but after 6", "ji nahi", "சரி பார்க்கலாம்", "हाँ अगर आप आए तो"]
GOOD = ["Yes.", "yes", "Yes, please.", "I confirm.", "Haan.", "haan ji", "haan theek hai", "ji haan", "ok thanks",
        "okay sir", "yes go ahead", "that’s correct", "हाँ, पुष्टि करता हूँ", "जी हाँ", "हां", "ஆம்", "ஆமாம்",
        "சரி", "ஆம், உறுதி செய்கிறேன்", "yes 👍"]

@pytest.mark.parametrize("text", BAD)
def test_no_write_without_clear_consent(text):
    t = Fake(); a, c = run(t, "tomorrow evening", text)
    assert t.writes == [] and a.get(c)["state"] == "AWAITING_CONFIRMATION"
    assert a.db.execute("SELECT COUNT(*) FROM actions").fetchone()[0] == 0

@pytest.mark.parametrize("text", GOOD)
def test_clear_consent_still_works(text):
    t = Fake(); a, c = run(t, "tomorrow evening", text)
    assert t.writes == ["reattempt"] and a.get(c)["state"] == "RESOLVED"

@pytest.mark.parametrize("text", ["no", "tomorrow morning", "morning instead", "I want to speak to a human", "STOP"])
def test_other_replies_never_execute_the_old_proposal(text):
    t = Fake(); run(t, "tomorrow evening", text)
    assert "reattempt" not in t.writes

def test_model_cannot_consent():
    assert nlu.llm_intent("do what you like", lambda s, u: '{"intent": "yes"}') is None

OPS = [("CUSTOMER_NOT_REACHABLE", "tomorrow evening", "reattempt"),
       ("ADDRESS_ISSUE", "flat 4 MG road, near temple, pincode 560038", "address"),
       ("COD_NOT_READY", "I will pay online", "payment-mode"),
       ("CUSTOMER_REFUSED", "cancel it", "rto")]

@pytest.mark.parametrize("reason,first,op", OPS)
def test_each_operation_unknown_then_no_resend_after_repeat(reason, first, op):
    t = Fake(reason, lose=True); a, c = run(t, first)
    a.db.execute("UPDATE conversations SET data=json_set(data,'$.city','Mumbai') WHERE id=?", (c,))
    if op == "address": a.handle(t, c, first)
    a.handle(t, c, "yes"); a.handle(t, c, "yes")
    assert t.writes == [op] and a.get(c)["state"] == "NEEDS_OPS"

def test_crash_mid_write_reads_instead_of_resending():
    class Crash(Fake):
        def write(self, *x):
            self.writes.append(x[2]); raise RuntimeError("process died")
    t = Crash(); a, c = run(t, "tomorrow evening")
    with pytest.raises(RuntimeError): a.handle(t, c, "yes")
    t.state = {"next_attempt": {"date": "2026-12-22", "slot": "evening"}}
    a.handle(t, c, "yes")
    assert t.writes == ["reattempt"] and a.get(c)["state"] == "RESOLVED"
