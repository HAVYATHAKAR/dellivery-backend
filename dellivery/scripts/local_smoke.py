"""Real uvicorn + real HTTP against a LOCAL FAKE TMS (not the sandbox). Checks all five writes and a restart.
Run from the project folder: python -m scripts.local_smoke"""
import json, os, subprocess, sys, tempfile, threading, time
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import httpx

REASON = {"R": "CUSTOMER_NOT_REACHABLE", "A": "ADDRESS_ISSUE", "P": "COD_NOT_READY", "X": "CUSTOMER_REFUSED",
          "S": "CUSTOMER_NOT_REACHABLE"}
posts = []

class TMS(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, body):
        data = json.dumps(body).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
    def do_GET(self):
        if "pincodes" in self.path: return self.send({"serviceable": True})
        awb = self.path.split("awb=")[-1]
        self.send({"data": [{"awb": awb, "reason_code": REASON.get(awb[:1]), "city": "Mumbai"}]})
    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        posts.append(self.path.split("/")[-1]); self.send({"ok": True})

def main():
    tms = ThreadingHTTPServer(("127.0.0.1", 0), TMS)
    threading.Thread(target=tms.serve_forever, daemon=True).start()
    env = {**os.environ, "TMS_BASE_URL": f"http://127.0.0.1:{tms.server_port}", "TMS_API_KEY": "fake",
           "ADMIN_TOKEN": "t", "DB_PATH": os.path.join(tempfile.mkdtemp(), "ndr.db"), "POLL_TMS": "false",
           "ENABLE_EVAL_ENDPOINTS": "false", "GROQ_API_KEY": ""}
    base, h = "http://127.0.0.1:8799", {"X-Admin-Token": "t"}
    def start():
        p = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", "8799"], env=env,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                httpx.get(base + "/health", trust_env=False); return p
            except httpx.TransportError: time.sleep(0.1)
        p.kill(); sys.exit("server did not start")
    web = httpx.Client(base_url=base, trust_env=False, timeout=30)
    def check(name, ok):
        print(("PASS " if ok else "FAIL ") + name)
        if not ok: check.failed = True
    check.failed = False
    server = start()
    try:
        day = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
        when = "day after tomorrow evening" if (day + timedelta(days=1)).weekday() == 6 else "tomorrow evening"
        flows = [("R001", [when, "yes"]), ("A001", ["flat 4 MG road, near temple, pincode 560038", "yes"]),
                 ("P001", ["I will pay online", "yes"]), ("X001", ["cancel it", "yes"]), ("S001", ["STOP"])]
        ids = {}
        for awb, turns in flows:
            ids[awb] = web.post("/api/webhooks/ndr", json={"awb": awb}, headers=h).json()["conversation_id"]
            for text in turns: web.post(f"/api/chat/{ids[awb]}", json={"text": text})
        check("five writes sent once each", sorted(posts) == ["address", "opt-out", "payment-mode", "reattempt", "rto"])
        check("webhook repeat ignored", web.post("/api/webhooks/ndr", json={"awb": "R001"}, headers=h).json() == {"created": False})
        check("eval endpoints off", web.post("/api/eval/conversations", json={"awb": "R002", "tms_api_key": "x"}).status_code == 404)
        check("ops needs token", web.get("/api/ops/metrics").status_code == 401)
        before = web.get("/api/ops/shipments", headers=h).json()
        server.terminate(); server.wait(); server = start()
        check("data survives restart", web.get("/api/ops/shipments", headers=h).json() == before and len(before) == 5)
        web.post(f"/api/chat/{ids['R001']}", json={"text": "yes"})
        check("no duplicate write after restart", len(posts) == 5)
    finally:
        server.terminate(); tms.shutdown()
    sys.exit(1 if check.failed else 0)

if __name__ == "__main__":
    main()
