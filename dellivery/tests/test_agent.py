from datetime import datetime
from app.agent import Agent, IST
from app.db import connect

class Fake:
    def __init__(self): self.writes = []
    def get_ndr(self, awb): return {"reason_code": "CUSTOMER_NOT_REACHABLE", "preferred_language": "en"}
    def write(self, *a): self.writes.append(a[2]); return {}

def setup(day=21):
    a, t = Agent(connect(":memory:"), lambda: datetime(2026, 12, day, tzinfo=IST)), Fake()
    return a, t, a.start(t, "AWB1")[0]

def test_write_only_after_confirmation_and_once():
    a, t, c = setup()
    a.handle(t, c, "tomorrow evening"); assert t.writes == []
    a.handle(t, c, "yes"); a.handle(t, c, "yes")
    assert t.writes == ["reattempt"]

def test_sunday_rejected():
    a, t, c = setup(26)
    assert "Sunday" in a.handle(t, c, "tomorrow evening")[0]["text"] and t.writes == []

def test_stop_opts_out():
    a, t, c = setup()
    a.handle(t, c, "STOP")
    assert t.writes == ["opt-out"] and a.handle(t, c, "tomorrow evening") == []
