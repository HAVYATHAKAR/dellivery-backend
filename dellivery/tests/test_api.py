import importlib
import pytest
from fastapi.testclient import TestClient

class Fake:
    def __init__(self, *a, **k): pass
    def get_ndr(self, awb): return {"reason_code": "CUSTOMER_NOT_REACHABLE", "preferred_language": "en"}
    def list_ndrs(self): return iter([{"awb": "AWB9"}])
    def write(self, *a): return {}

@pytest.fixture
def web(monkeypatch, tmp_path):
    for k, v in {"DB_PATH": str(tmp_path / "a.db"), "ENABLE_EVAL_ENDPOINTS": "true", "ADMIN_TOKEN": "adm",
                 "TMS_API_KEY": "k"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    import app.main
    main = importlib.reload(app.main)
    monkeypatch.setattr(main, "TMSClient", Fake)
    return TestClient(main.app), main

ADMIN = {"X-Admin-Token": "adm"}



def test_eval_contract_and_ops(web):
    from datetime import datetime, timezone, timedelta

    c, main = web

    # Freeze test time to Monday, December 28, 2026.
    # Therefore "tomorrow" is Tuesday, a valid delivery day.
    main.agent.now = lambda: datetime(
        2026, 12, 28, 10, 0,
        tzinfo=timezone(timedelta(hours=5, minutes=30))
    )

    # Step 1: Create conversation
    r = c.post(
        "/api/eval/conversations",
        json={"awb": "AWB1", "tms_api_key": "x"}
    ).json()

    assert set(r) == {"conversation_id", "messages"}
    assert set(r["messages"][0]) == {"text"}

    cid = r["conversation_id"]
    url = f"/api/eval/conversations/{cid}/messages"
    ops = f"/api/ops/conversations/{cid}"

    # Step 2: Customer requests reattempt
    c.post(url, json={"text": "tomorrow evening"})

    # Step 3: Human operator takes over
    takeover = c.post(ops + "/takeover", headers=ADMIN)
    assert takeover.status_code == 200

    # Step 4: Confirmation during takeover is ignored
    ignored = c.post(url, json={"text": "yes"})
    assert ignored.json() == {"messages": []}

    # Step 5: Release operator takeover
    release = c.post(ops + "/release", headers=ADMIN)
    assert release.json() == {"state": "AWAITING_DETAILS"}

    # Step 6: Customer requests reattempt again
    c.post(url, json={"text": "tomorrow evening"})

    # Step 7: Customer confirms
    confirmation = c.post(url, json={"text": "yes"})
    assert set(confirmation.json()) == {"messages"}

    # Step 8: Verify metrics
    m = c.get(
        "/api/ops/metrics",
        headers=ADMIN
    ).json()

    assert m["rescued"] == 1, f"Expected 1 rescued shipment, got {m}"
    assert m["rescued_pct_of_contacted"] == 100, f"Unexpected rescue percentage: {m}"
    assert m["action_success_pct"] == 100, f"Unexpected action success: {m}"

    # Step 9: Verify completed action
    shipments = c.get(
        "/api/ops/shipments?action_status=done",
        headers=ADMIN
    ).json()

    assert len(shipments) == 1

def test_auth_webhook_chat_pages(web):
    c, main = web
    assert c.get("/api/ops/metrics").status_code == 401
    assert c.post("/api/webhooks/ndr", json={"awb": "AWB2"}).status_code == 401
    r = c.post("/api/webhooks/ndr", json={"awb": "AWB2"}, headers=ADMIN).json()
    assert c.post("/api/webhooks/ndr", json={"awb": "AWB2"}, headers=ADMIN).json() == {"created": False}
    cid = r["conversation_id"]
    assert len(c.post(f"/api/chat/{cid}", json={"text": "tomorrow evening"}).json()["messages"]) == 3
    assert c.get("/api/chat/nope").status_code == 404
    for page in ("/", "/ops.html", "/chat.html", "/settings.html", "/health"):
        assert c.get(page).status_code == 200

def test_polling_creates_once(web):
    c, main = web
    assert len(main.poll(main.agent, Fake())) == 1 and main.poll(main.agent, Fake()) == []

def test_intake_carries_tenant(web, monkeypatch):
    c, main = web
    monkeypatch.setenv("TMS_TENANT", "t1")
    [cid] = main.poll(main.agent, Fake())
    assert main.agent.get(cid)["tenant"] == "t1"
