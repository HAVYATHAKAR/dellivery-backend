> HISTORICAL. Superseded by reports/FINAL_BACKEND_COMPLETION_REPORT.md and reports/FINAL_HANDOFF.md.

# Frontend handoff: backend API
Base: same origin. JSON in and out. Static files in frontend/ are served at /. Interactive schema: /docs.
Errors are {"detail": ...}: 401 bad token, 404 unknown/disabled, 409 wrong state, 422 invalid input,
429 rate limited (Retry-After: 60), 502 TMS failed, 503 not configured. Unhandled errors are a plain 500.

## Customer chat (no header; the conversation id is the credential)
- GET /api/chat/{cid} -> {"messages":[{"sender":"agent|customer|operator","text":"..."}]}
- POST /api/chat/{cid} {"text": 1..1000 chars} -> same shape. There is no state field here.

## Ops (header X-Admin-Token)
- GET /api/ops/shipments?awb&state&reason&brand&lang&outcome&action_status -> [{id,awb,brand,reason,lang,state,outcome}]
- GET /api/ops/conversations/{cid} -> {state, messages[{sender,text,at}], actions[{op,status,at}], timeline[{type,detail,at}]}
- POST .../{cid}/takeover, .../release -> {"state": ...}
- POST .../{cid}/messages {"text"} -> {"sent":true}  (only in HUMAN_TAKEOVER)
- POST .../{cid}/reconcile -> {"status":"done|unknown"}  (reads only)
- POST .../{cid}/resolve {"status":"done|failed"} -> {"status": ...}  (records a manual check)
- GET /api/ops/metrics -> {ndr_shipments,contacted,resolved,reattempts,rto_confirmed,rescued,
  rescued_pct_of_contacted,avg_resolution_seconds|null,actions{status:n},action_success_pct,action_failed_pct,action_unknown_pct}
`at` is Unix seconds.

## Webhook (header X-Admin-Token)
POST /api/webhooks/ndr {"awb": 3-60 of letters, digits, _ -} -> {"created":true,"conversation_id"} or {"created":false}

## LLM settings (header X-Tenant-Token; tokens from TENANT_TOKENS)
Prefix /api/settings/llm
- GET "" -> {configs:[{brand,provider,model,fallback,last_error,api_key(masked)}], default:"groq"|null}
- POST /test, PUT "" {provider: groq|openai|anthropic|gemini, model, api_key: 8-400, brand:"", fallback:false}
  -> {ok, error?} / {saved:true}
- DELETE "?brand=" -> {deleted:true}
- GET /usage -> [{provider,model,customer_key,calls,succeeded,input_tokens,output_tokens,avg_latency_ms}]

## Eval (only when ENABLE_EVAL_ENDPOINTS=true)
- POST /api/eval/conversations {awb, tms_api_key} -> {conversation_id, messages:[{text}]}
- POST /api/eval/conversations/{cid}/messages {text} -> {messages:[{text}]}
Keys are held in memory only; after a restart this returns 404.
GET /health -> {"ok":true}

## States
AWAITING_DETAILS (waiting for details) · AWAITING_CONFIRMATION (needs a plain yes/no) · RESOLVED (write confirmed) ·
NEEDS_OPS (unknown/failed write, unrecognised parcel, human request, no reply) · HUMAN_TAKEOVER · OPTED_OUT ·
CLOSED (abusive chat ended). In non-open states customer messages are stored and get no reply (STOP still works).
Action status: pending, done, failed, unknown. Show pending/unknown as "not confirmed", never as success.

## Frontend notes (not changed)
Settings, chat and ops pages were written minimal: check their error handling for 429/502 when you redesign.

## Run
See FINAL_HANDOFF.md. Environment variables are listed and commented in .env.example.
