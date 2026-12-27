import asyncio, json, logging, os, secrets, time
from collections import deque
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Header, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from .agent import Agent, OUTCOMES, payload_for
from .db import connect, event
from .intake import poll
from .settings import router as settings_router
from .tms import BASE_URL, TMSClient, TMSError, TMSUnavailable, idempotency_key

log = logging.getLogger("dellivery")
agent = Agent(connect())
clients: dict = {}  # conversation id -> TMSClient. Memory only, so eval keys are never stored.
lock = asyncio.Lock()  # one turn at a time: simple protection against double writes

@asynccontextmanager
async def lifespan(app):
    async def loop():
        while True:
            try:
                async with lock: agent.remind_due(int(os.getenv("REMINDER_SECONDS", "1800")))
                if os.getenv("POLL_TMS") == "true" and server_tms():
                    async with lock: await asyncio.to_thread(poll, agent, server_tms())
            except Exception as e:  # one bad cycle must not kill the loop
                log.warning("background cycle failed: %s", type(e).__name__)
            await asyncio.sleep(30)
    task = asyncio.create_task(loop()); yield; task.cancel()

app = FastAPI(title="Dellivery NDR Rescue", lifespan=lifespan)

# In-process sliding window per peer address. X-Forwarded-For is deliberately not read here.
hits: dict = {}

@app.middleware("http")
async def rate_limit(request, call_next):
    limit = int(os.getenv("RATE_LIMIT_PER_MINUTE", "120"))
    if limit <= 0 or not request.url.path.startswith("/api/"):
        return await call_next(request)
    peer, now = request.client.host if request.client else "?", time.monotonic()
    def window(kind):
        if len(hits) > 10000: hits.clear()  # bound memory
        q = hits.setdefault((peer, kind), deque())
        while q and now - q[0] >= 60: q.popleft()
        return q
    failures, writes = window("auth"), window("write")
    write = request.method not in ("GET", "HEAD", "OPTIONS")
    if len(failures) >= 20 or (write and len(writes) >= limit):  # 20 bad tokens a minute, then wait
        return JSONResponse({"detail": "too many requests"}, 429, {"Retry-After": "60"})
    if write: writes.append(now)
    response = await call_next(request)
    if response.status_code == 401: failures.append(now)
    return response

# Browser origins allowed to call the API (e.g. the Vercel site). Empty = same origin only. "*" is ignored.
# Added after the rate limiter so it wraps it, and 429 responses stay readable by the browser.
origins = [o.strip().rstrip("/") for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o.strip() not in ("", "*")]
if origins:
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST", "PUT", "DELETE"],
                       allow_headers=["Content-Type", "X-Admin-Token", "X-Tenant-Token"], expose_headers=["Retry-After"])

def server_tms():
    """Client for the deployment's own TMS tenant (webhook, polling, browser chat)."""
    key = os.getenv("TMS_API_KEY")
    if key and "server" not in clients:
        clients["server"] = TMSClient(key, base_url=os.getenv("TMS_BASE_URL") or BASE_URL)
    return clients.get("server")

class Start(BaseModel):
    awb: str = Field(pattern=r"^[\w-]{3,60}$")
    tms_api_key: str
class Text(BaseModel):
    text: str = Field(min_length=1, max_length=1000)

async def run(fn, *a):
    async with lock:
        try: return await asyncio.to_thread(fn, *a)
        except LookupError as e: raise HTTPException(404, str(e))
        except (TMSError, TMSUnavailable): raise HTTPException(502, "TMS request failed")

def eval_on():
    if os.getenv("ENABLE_EVAL_ENDPOINTS") != "true": raise HTTPException(404)

@app.post("/api/eval/conversations", dependencies=[Depends(eval_on)])
async def start(body: Start):
    tms = TMSClient(body.tms_api_key, base_url=os.getenv("TMS_BASE_URL") or BASE_URL)
    cid, messages = await run(agent.start, tms, body.awb)
    clients[cid] = tms
    return {"conversation_id": cid, "messages": messages}

@app.post("/api/eval/conversations/{cid}/messages", dependencies=[Depends(eval_on)])
async def message(cid: str, body: Text):
    if cid not in clients: raise HTTPException(404, "unknown conversation")
    return {"messages": await run(agent.handle, clients[cid], cid, body.text)}

def admin(x_admin_token: str = Header("")):
    token = os.getenv("ADMIN_TOKEN")
    if not token or not secrets.compare_digest(x_admin_token.encode(), token.encode()): raise HTTPException(401)

def rows(sql, *a): return [dict(r) for r in agent.db.execute(sql, a)]

@app.get("/api/ops/shipments", dependencies=[Depends(admin)])
def shipments(awb: str = "", state: str = "", reason: str = "", brand: str = "", lang: str = "", outcome: str = "",
              action_status: str = ""):
    f = {k: v for k, v in dict(awb=awb, state=state, reason=reason, brand=brand, lang=lang, outcome=outcome).items() if v}
    where = [f"c.{k}=?" for k in f]
    args = list(f.values())
    if action_status:
        where.append("EXISTS(SELECT 1 FROM actions a WHERE a.cid=c.id AND a.status=?)"); args.append(action_status)
    return rows("SELECT id,awb,brand,reason,lang,state,outcome FROM conversations c WHERE "
                + (" AND ".join(where) or "1") + " ORDER BY created DESC", *args)

@app.get("/api/ops/conversations/{cid}", dependencies=[Depends(admin)])
def conversation(cid: str):
    if not agent.get(cid): raise HTTPException(404)
    return {"state": agent.get(cid)["state"],
            "messages": rows("SELECT sender,text,at FROM messages WHERE cid=? ORDER BY id", cid),
            "actions": rows("SELECT op,status,at FROM actions WHERE cid=?", cid),
            "timeline": rows("SELECT type,detail,at FROM events WHERE awb=? ORDER BY id", agent.get(cid)["awb"])}

def _takeover(cid: str):
    c = agent.get(cid)
    if not c or c["state"] in ("OPTED_OUT", "HUMAN_TAKEOVER"): raise HTTPException(409)
    data = {**json.loads(c["data"]), "before_takeover": c["state"]}
    agent.set(cid, state="HUMAN_TAKEOVER", data=json.dumps(data))
    event(agent.db, c["awb"], cid, "human_takeover")
    return {"state": "HUMAN_TAKEOVER"}

def _release(cid: str):
    c = agent.get(cid)
    if not c or c["state"] != "HUMAN_TAKEOVER": raise HTTPException(409)
    state = json.loads(c["data"]).get("before_takeover", "NEEDS_OPS")
    if state == "AWAITING_CONFIRMATION": state = "AWAITING_DETAILS"  # ask again after a human step
    agent.set(cid, state=state); event(agent.db, c["awb"], cid, "takeover_released")
    return {"state": state}

@app.post("/api/ops/conversations/{cid}/takeover", dependencies=[Depends(admin)])
async def takeover(cid: str):
    async with lock: return _takeover(cid)

@app.post("/api/ops/conversations/{cid}/release", dependencies=[Depends(admin)])
async def release(cid: str):
    async with lock: return _release(cid)

def unresolved(cid):
    c = agent.get(cid)
    if not c: raise HTTPException(404)
    a = agent.db.execute("SELECT key,op FROM actions WHERE cid=? AND status IN ('pending','unknown') "
                         "ORDER BY at DESC", (cid,)).fetchone()
    if not a: raise HTTPException(409, "no unresolved action")
    return c, a

def settle(c, a, status, how):
    agent.db.execute("UPDATE actions SET status=? WHERE key=?", (status, a["key"]))
    event(agent.db, c["awb"], c["id"], how, f'{a["op"]} {status}')
    if status == "done" and c["state"] != "OPTED_OUT":
        agent.set(c["id"], state="RESOLVED", outcome=OUTCOMES[a["op"]], resolved=time.time())

@app.post("/api/ops/conversations/{cid}/reconcile", dependencies=[Depends(admin)])
async def reconcile(cid: str):
    """Read-only against the TMS: it never resends a write."""
    async with lock:
        c, a = unresolved(cid)
        tms = chat_client(cid)
        try:
            payload = payload_for(a["op"], json.loads(c["data"]))
        except KeyError:
            payload = None
        if payload is None or idempotency_key(cid, c["awb"], a["op"], payload) != a["key"]:
            raise HTTPException(409, "cannot rebuild the original request; check the TMS by hand")
        status = await asyncio.to_thread(agent.reconcile, tms, c, a["op"], payload)
        if status == "done": settle(c, a, status, "ops_reconciled")
        return {"status": status}

class Resolution(BaseModel):
    status: str = Field(pattern="^(done|failed)$")

@app.post("/api/ops/conversations/{cid}/resolve", dependencies=[Depends(admin)])
async def resolve(cid: str, body: Resolution):
    """An operator records what they verified in the TMS. Nothing is sent."""
    async with lock:
        c, a = unresolved(cid)
        settle(c, a, body.status, "ops_resolved")
        return {"status": body.status}

@app.post("/api/ops/conversations/{cid}/messages", dependencies=[Depends(admin)])
def operator(cid: str, body: Text):
    c = agent.get(cid)
    if not c or c["state"] != "HUMAN_TAKEOVER": raise HTTPException(409)
    agent.db.execute("INSERT INTO messages(cid,sender,text,at) VALUES(?,'operator',?,?)", (cid, body.text, time.time()))
    event(agent.db, c["awb"], cid, "operator_message")
    return {"sent": True}

@app.get("/api/ops/metrics", dependencies=[Depends(admin)])
def metrics():
    """Denominator for percentages is contacted shipments. "Rescued" means a confirmed rescue action
    in the TMS, not proof of delivery."""
    def one(sql): return agent.db.execute(sql).fetchone()[0]
    shipments_ = one("SELECT COUNT(DISTINCT awb) FROM conversations")
    contacted = one("SELECT COUNT(DISTINCT awb) FROM events WHERE type='customer_contacted'")
    rescued = one("SELECT COUNT(DISTINCT awb) FROM conversations WHERE outcome IN ('reattempt','address_update','prepaid')")
    writes = {r["status"]: r["n"] for r in rows("SELECT status, COUNT(*) n FROM actions GROUP BY status")}
    total_writes = sum(writes.values())
    pct = lambda n, d: round(100 * n / d, 1) if d else 0
    return {"ndr_shipments": shipments_, "contacted": contacted,
            "resolved": one("SELECT COUNT(*) FROM conversations WHERE resolved IS NOT NULL"),
            "reattempts": one("SELECT COUNT(*) FROM conversations WHERE outcome='reattempt'"),
            "rto_confirmed": one("SELECT COUNT(*) FROM conversations WHERE outcome='rto'"),
            "rescued": rescued, "rescued_pct_of_contacted": pct(rescued, contacted),
            "avg_resolution_seconds": one("SELECT AVG(resolved-created) FROM conversations WHERE resolved IS NOT NULL"),
            "actions": writes, "action_success_pct": pct(writes.get("done", 0), total_writes),
            "action_failed_pct": pct(writes.get("failed", 0), total_writes),
            "action_unknown_pct": pct(writes.get("unknown", 0), total_writes)}

class Webhook(BaseModel):
    awb: str = Field(pattern=r"^[\w-]{3,60}$")

@app.post("/api/webhooks/ndr", dependencies=[Depends(admin)])
async def webhook(body: Webhook):
    tms = server_tms()
    if not tms: raise HTTPException(503, "TMS_API_KEY not set")
    def create():  # check and insert under one lock, so a repeated webhook cannot double-contact
        if rows("SELECT 1 FROM conversations WHERE awb=?", body.awb): return None
        return agent.start(tms, body.awb, os.getenv("TMS_TENANT", ""))[0]
    cid = await run(create)
    if not cid: return {"created": False}
    clients[cid] = tms
    return {"created": True, "conversation_id": cid}

# Browser chat. The random 128-bit conversation id is the customer's access link.
def chat_client(cid):
    c = agent.get(cid)
    if not c: raise HTTPException(404)
    tms = clients.get(cid) or server_tms()
    if not tms: raise HTTPException(503, "no TMS credentials for this conversation")
    return tms

def history(cid): return {"messages": rows("SELECT sender,text FROM messages WHERE cid=? ORDER BY id", cid)}

@app.get("/api/chat/{cid}")
def chat_history(cid: str):
    if not agent.get(cid): raise HTTPException(404)
    return history(cid)

@app.post("/api/chat/{cid}")
async def chat_send(cid: str, body: Text):
    await run(agent.handle, chat_client(cid), cid, body.text)
    return history(cid)

app.include_router(settings_router(agent.db))

@app.get("/health")
def health(): return {"ok": True}
app.mount("/", StaticFiles(directory=Path(__file__).parent.parent / "frontend", html=True))
