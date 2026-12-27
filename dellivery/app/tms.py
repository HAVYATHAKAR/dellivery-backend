"""Reliable client for the Dellivery TMS: rate limit, retry, pagination, idempotency."""
import hashlib, json, random, time, uuid
from collections import deque
from threading import Lock
import httpx

BASE_URL = "https://d2fx6o52qv8n2b.cloudfront.net"

class TMSError(Exception):
    """The TMS definitely rejected the request (4xx). Do not retry."""
    def __init__(self, status, body):
        super().__init__(f"TMS rejected request with HTTP {status}")
        self.status, self.body = status, body

class TMSUnavailable(Exception):
    """Retries exhausted. For a write, the outcome is UNKNOWN: reconcile first."""

class RateLimiter:
    """Sliding window: at most `limit` calls in any `window` seconds."""
    def __init__(self, limit=26, window=60.0, clock=time.monotonic, sleep=time.sleep):
        self.limit, self.window, self.clock, self.sleep = limit, window, clock, sleep
        self.calls, self.lock = deque(), Lock()

    def acquire(self):
        with self.lock:
            now = self.clock()
            while self.calls and now - self.calls[0] >= self.window:
                self.calls.popleft()
            if len(self.calls) >= self.limit:
                self.sleep(self.window - (now - self.calls[0]))
                self.calls.popleft()
            self.calls.append(self.clock())

_limiters: dict = {}  # one per API key, shared by all clients in this process

def idempotency_key(action_id: str, awb: str, operation: str, payload: dict) -> str:
    """Same logical action gives the same key, even after a restart."""
    raw = json.dumps([action_id, awb, operation, payload], sort_keys=True, ensure_ascii=False)
    return str(uuid.UUID(hashlib.sha256(raw.encode()).hexdigest()[:32]))

class TMSClient:
    def __init__(self, api_key, base_url=BASE_URL, transport=None, limiter=None,
                 sleep=time.sleep, max_attempts=5):
        self.http = httpx.Client(base_url=base_url, transport=transport, timeout=10,
                                 headers={"Authorization": f"Bearer {api_key}"})
        key_hash = hashlib.sha256(api_key.encode()).hexdigest()
        self.limiter = limiter or _limiters.setdefault(key_hash, RateLimiter())
        self.sleep, self.max_attempts = sleep, max_attempts

    def request(self, method, path, **kwargs):
        last, ambiguous = "unknown", False
        for attempt in range(self.max_attempts):
            self.limiter.acquire()  # retries count against the limit too
            wait = 0.5 * 2 ** attempt + random.uniform(0, 0.5)
            try:
                r = self.http.request(method, path, **kwargs)
                if r.status_code < 400:
                    return r.json()
                if r.status_code == 429:
                    wait = float(r.headers.get("Retry-After", wait))
                elif r.status_code < 500:
                    # A rejection after a lost or 5xx write does not prove the first try failed.
                    if ambiguous and method == "POST":
                        raise TMSUnavailable(f"HTTP {r.status_code} after an unclear attempt")
                    raise TMSError(r.status_code, r.text)
                else:
                    ambiguous = True
                last = f"HTTP {r.status_code}"
            except (httpx.TransportError, ValueError) as e:  # timeout, reset, broken JSON
                last, ambiguous = type(e).__name__, True
            if attempt + 1 < self.max_attempts:
                self.sleep(wait)
        raise TMSUnavailable(last)

    
    def list_ndrs(self, status="open"):
        page = 1

        while page:
            data = self.request(
                "GET",
                "/v1/ndr",
                params={
                    "status": status,
                    "page": page,
                    "per_page": 50
                }
            )

            items = data.get("data", data.get("items", []))

            if not isinstance(items, list):
                raise ValueError("Unexpected TMS NDR response format")

            yield from items
            page = data.get("next_page")


    def get_ndr(self, awb):
        return self.request("GET", "/v1/ndr", params={"awb": awb})

    def shipment(self, awb):
        return self.request("GET", f"/v1/shipments/{awb}")

    def pincode(self, code):
        return self.request("GET", f"/v1/pincodes/{code}")

    def write(self, action_id, awb, operation, payload):
        """operation: reattempt | address | payment-mode | rto | opt-out"""
        key = idempotency_key(action_id, awb, operation, payload)
        return self.request("POST", f"/v1/shipments/{awb}/{operation}",
                            json=payload, headers={"Idempotency-Key": key})
