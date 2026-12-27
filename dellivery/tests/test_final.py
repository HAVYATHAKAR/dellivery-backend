import json
import httpx, pytest
from app.tms import RateLimiter
from scripts.verify_writeback import OnePost, main
from tests.test_audit import Fake, run
from tests.test_api import web  # noqa: F401

@pytest.mark.parametrize("text,slot", [("not morning, tomorrow evening", "evening"),
    ("subah nahi, kal shaam", "evening"), ("Not evening, tomorrow morning.", "morning")])
def test_rejected_slot_is_not_booked(text, slot):
    t = Fake(); a, c = run(t, "tomorrow evening", text)
    assert json.loads(a.get(c)["data"])["slot"] == slot

@pytest.mark.parametrize("text", ["not evening", "evening nahi", "not tomorrow morning", "सुबह नहीं, शाम नहीं"])
def test_rejection_alone_voids_the_proposal(text):
    t = Fake(); run(t, "tomorrow evening", text, "yes")
    assert t.writes == []

@pytest.mark.parametrize("text", ["This isn't my parcel.", "This isn’t my order", "it is not mine"])
def test_not_my_parcel(text):
    t = Fake(); a, c = run(t, text)
    assert a.get(c)["outcome"] == "unrecognized_parcel" and t.writes == []

def test_rate_limit_ignores_forwarded_header(web, monkeypatch):
    c, _ = web
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "3")
    codes = [c.post("/api/chat/nope", json={"text": "x"}, headers={"X-Forwarded-For": str(i)}).status_code
             for i in range(5)]
    assert codes == [404, 404, 404, 429, 429]
    assert c.get("/health").status_code == 200

def test_bad_token_guessing_is_limited(web):
    c, _ = web
    codes = [c.get("/api/ops/metrics", headers={"X-Admin-Token": "no"}).status_code for _ in range(22)]
    assert codes[19] == 401 and codes[20] == 429

def test_eval_disabled_unless_enabled(web, monkeypatch):
    c, _ = web
    monkeypatch.delenv("ENABLE_EVAL_ENDPOINTS")
    assert c.post("/api/eval/conversations", json={"awb": "AWB1", "tms_api_key": "x"}).status_code == 404

@pytest.mark.parametrize("post_status", [200, 500])
def test_writeback_script_sends_once(tmp_path, post_status):
    posts, ship = [], {"status": "NDR", "next_attempt": None, "opted_out": False}
    def handler(r):
        if r.method == "POST":
            posts.append(r.url.path)
            if r.url.path.endswith("sandbox/ndr"): return httpx.Response(500)
            if post_status == 200: ship["next_attempt"] = {"date": json.loads(r.content)["date"], "slot": "evening"}
            return httpx.Response(post_status, json={})
        if r.url.path == "/v1/ndr":
            name = json.loads((tmp_path / "state.json").read_text())["name"]
            return httpx.Response(200, json={"data": [{"awb": "NEW1", "reason_code": "CUSTOMER_NOT_REACHABLE",
                                                       "customer": {"name": name}}], "next_page": None})
        return httpx.Response(200, json=ship)
    tms = OnePost("k", transport=httpx.MockTransport(handler), limiter=RateLimiter(1000), sleep=lambda s: None)
    import scripts.verify_writeback as v
    v.time.sleep, real = (lambda s: None), v.time.sleep
    try:
        main(tms, tmp_path, ask=lambda _: "yes"); main(tms, tmp_path, ask=lambda _: "yes")
    finally:
        v.time.sleep = real
    assert posts == ["/v1/sandbox/ndr", "/v1/shipments/NEW1/reattempt"]
