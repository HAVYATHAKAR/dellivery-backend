import httpx, pytest
from app.tms import TMSClient, TMSError, RateLimiter

def client(handler, sleeps):
    return TMSClient("k", transport=httpx.MockTransport(handler),
                     limiter=RateLimiter(1000), sleep=sleeps.append)

def test_lost_response_retries_with_same_key():
    applied, calls = {}, []
    def handler(req):
        key = req.headers["Idempotency-Key"]; calls.append(key)
        applied[key] = True                      # server saved the write...
        if len(calls) == 1:
            raise httpx.ReadTimeout("lost")      # ...but the reply was lost
        return httpx.Response(200, json={"ok": True})
    assert client(handler, []).write("c1:1", "A", "rto", {"reason": "x"}) == {"ok": True}
    assert len(calls) == 2 and len(applied) == 1

def test_429_honours_retry_after():
    replies = iter([httpx.Response(429, headers={"Retry-After": "7"}), httpx.Response(200, json={})])
    sleeps = []
    client(lambda r: next(replies), sleeps).shipment("A")
    assert sleeps == [7.0]

def test_4xx_is_not_retried():
    calls = []
    def handler(r):
        calls.append(1); return httpx.Response(400, json={})
    with pytest.raises(TMSError):
        client(handler, []).shipment("A")
    assert len(calls) == 1

def test_pagination():
    def handler(r):
        p = int(r.url.params["page"])
        return httpx.Response(200, json={"items": [p], "next_page": 2 if p == 1 else None})
    assert list(client(handler, []).list_ndrs()) == [1, 2]

def test_rate_limiter_waits():
    now, sleeps = [0.0], []
    lim = RateLimiter(2, 60, clock=lambda: now[0],
                      sleep=lambda s: (sleeps.append(s), now.__setitem__(0, now[0] + s)))
    for _ in range(3): lim.acquire()
    assert sleeps == [60.0]
