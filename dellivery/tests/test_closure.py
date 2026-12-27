import importlib
import httpx, pytest
from fastapi.testclient import TestClient
from app.tms import RateLimiter
from scripts import verify_writeback as v

REQ = {"date": "2026-12-29", "slot": "evening"}

@pytest.mark.parametrize("status,shipment,want", [
    (200, {"next_attempt": REQ}, "PASS"), (500, {"next_attempt": REQ}, "PASS"),
    (200, {"next_attempt": None}, "UNKNOWN"), (200, None, "UNKNOWN"), (500, {"next_attempt": None}, "UNKNOWN"),
    (None, {"next_attempt": None}, "UNKNOWN"), (400, {"next_attempt": None}, "FAIL"), (409, None, "FAIL"),
    (200, {"next_attempt": {"date": "2026-12-30", "slot": "morning"}}, "FAIL"),
    (200, {"next_attempt": {"when": "soon"}}, "UNKNOWN"), (200, {"next_attempt": "2026-12-29"}, "UNKNOWN")])
def test_verdict(status, shipment, want):
    assert v.verdict(status, REQ, shipment) == want

@pytest.mark.parametrize("post,want", [(200, "UNKNOWN"), (400, "FAIL")])
def test_script_does_not_trust_post(tmp_path, monkeypatch, post, want):
    monkeypatch.setattr(v.time, "sleep", lambda s: None)
    posts = []
    def handler(r):
        if r.method == "POST":
            posts.append(1)
            return httpx.Response(200, json={"awb": "NEW1"}) if "sandbox" in r.url.path else httpx.Response(post, json={})
        if r.url.path == "/v1/ndr":
            return httpx.Response(200, json={"data": [{"awb": "NEW1", "reason_code": "CUSTOMER_NOT_REACHABLE"}]})
        return httpx.Response(200, json={"status": "NDR", "next_attempt": None})
    tms = v.OnePost("k", transport=httpx.MockTransport(handler), limiter=RateLimiter(1000), sleep=lambda s: None)
    assert v.main(tms, tmp_path, ask=lambda _: "yes") == want
    assert v.main(tms, tmp_path, ask=lambda _: "yes") == want and len(posts) == 2

def test_cors(monkeypatch, tmp_path):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "c.db"))
    monkeypatch.setenv("ALLOWED_ORIGINS", "https://a.vercel.app, *")
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "1")
    import app.main
    c = TestClient(importlib.reload(app.main).app)
    pre = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "x-admin-token"}
    ok = c.options("/api/chat/x", headers={"Origin": "https://a.vercel.app", **pre})
    assert ok.headers["access-control-allow-origin"] == "https://a.vercel.app"
    bad = c.options("/api/chat/x", headers={"Origin": "https://evil.example", **pre})
    assert "access-control-allow-origin" not in bad.headers
    for _ in range(2):
        r = c.post("/api/chat/x", json={"text": "a"}, headers={"Origin": "https://a.vercel.app"})
    assert r.status_code == 429 and r.headers["access-control-allow-origin"] == "https://a.vercel.app"
    monkeypatch.setenv("ALLOWED_ORIGINS", "")
    importlib.reload(app.main)
