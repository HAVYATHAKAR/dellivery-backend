# Frontend integration guide (Figma AI -> Vercel)

## Before you deploy to Vercel
- The browser needs a PUBLIC HTTPS backend. The current compose file listens on 127.0.0.1 only, and nothing is
  hosted yet. Putting it behind HTTPS makes it public: use a long ADMIN_TOKEN, keep eval off.
- Never put TMS, Groq or ADMIN tokens in frontend code or in VITE_/NEXT_PUBLIC_ variables (they ship to every
  visitor). The operator types the admin token at runtime; keep it in memory or sessionStorage.

## Base URL and CORS
Frontend: one public variable, e.g. VITE_API_BASE_URL=https://api.example.com (Next.js: NEXT_PUBLIC_API_BASE_URL).
Backend: ALLOWED_ORIGINS=https://your-app.vercel.app,http://localhost:5173
Exact origins, no trailing path; each Vercel preview URL is a different origin. Restart after changing.
Allowed: GET POST PUT DELETE; headers Content-Type, X-Admin-Token, X-Tenant-Token. No cookies.

    const BASE = import.meta.env.VITE_API_BASE_URL;
    async function api(path, {method = "GET", body, headers = {}} = {}) {
      const r = await fetch(BASE + path, {method, body: body && JSON.stringify(body),
        headers: {...(body && {"Content-Type": "application/json"}), ...headers}});
      const data = await r.json().catch(() => ({}));
      if (!r.ok) throw Object.assign(new Error(typeof data.detail === "string" ? data.detail : "Request failed"),
                                     {status: r.status});
      return data;
    }

## Errors
{"detail": "text"} except 422, where detail is [{type,loc,msg,input}]. 500 is plain text.
401 bad token · 404 unknown or disabled · 409 wrong state / nothing to reconcile · 429 wait Retry-After seconds
(120 writes/min per address; 20 bad tokens/min) · 502 TMS failed · 503 server not configured.

## Customer (no header; conversation id is the secret link)
The built-in page is /chat.html#{cid}; your app needs its own route carrying the id.
- GET /api/chat/{cid}
- POST /api/chat/{cid}  {"text": "tomorrow evening"}   (1-1000 chars)
Both return {"messages":[{"sender":"agent","text":"..."},{"sender":"customer","text":"..."}]} (full history;
sender may also be "operator"). No state, timestamps or push: poll every ~5 s.
The backend sends no SMS/WhatsApp; the link reaches a customer only if you deliver it. 404 unknown id.

## Operations (header X-Admin-Token)
- GET /api/ops/shipments?awb=&state=&reason=&brand=&lang=&outcome=&action_status=
  -> [{"id","awb","brand":null,"reason","lang","state","outcome":null}]  (newest first, not paginated)
- GET /api/ops/conversations/{id}
  -> {"state", "messages":[{sender,text,at}], "actions":[{op,status,at}], "timeline":[{type,detail,at}]}
- POST .../{id}/takeover -> {"state":"HUMAN_TAKEOVER"}   (409 if opted out or already taken)
- POST .../{id}/messages {"text"} -> {"sent":true}       (only during takeover, else 409)
- POST .../{id}/release -> {"state":"..."}               (a pending confirmation returns as AWAITING_DETAILS)
- POST .../{id}/reconcile -> {"status":"done"|"unknown"} (reads the TMS only)
- POST .../{id}/resolve {"status":"done"|"failed"} -> {"status"}  (records what a person checked; confirm first)
- GET /api/ops/metrics -> {ndr_shipments, contacted, resolved, reattempts, rto_confirmed, rescued,
  rescued_pct_of_contacted, avg_resolution_seconds|null, actions:{status:n}, action_success_pct,
  action_failed_pct, action_unknown_pct}
`at` = Unix seconds. reason: CUSTOMER_NOT_REACHABLE, ADDRESS_ISSUE, COD_NOT_READY, CUSTOMER_REFUSED (others possible).
lang: en, hi, hinglish, ta. op: reattempt, address, payment-mode, rto, opt-out.

## Conversation states
| state | meaning | ops UI |
|---|---|---|
| AWAITING_DETAILS | waiting for the customer | |
| AWAITING_CONFIRMATION | proposal needs yes/no | |
| RESOLVED | TMS accepted or a read confirmed | |
| NEEDS_OPS | unknown/failed write, unrecognised parcel, human request, no reply | highlight |
| HUMAN_TAKEOVER | operator replies | show composer |
| OPTED_OUT | no more contact | disable actions |
| CLOSED | ended after abuse | |
Action status pending/unknown means NOT confirmed: never show it as success.
outcome: reattempt, address_update, prepaid, rto, opt_out, close_politely, unrecognized_parcel, human_requested, no_reply, null.
Outside the two AWAITING states a customer message is stored but gets no reply (STOP still works).

## Webhook (server to server, header X-Admin-Token; do not call from the browser)
POST /api/webhooks/ndr {"awb":"AWB100"}  (3-60 letters, digits, _ -)
-> {"created":true,"conversation_id":"..."} | {"created":false}. 503 without TMS_API_KEY.

## LLM settings (header X-Tenant-Token, from TENANT_TOKENS), prefix /api/settings/llm
- GET "" -> {"configs":[{brand,provider,model,fallback,last_error,api_key:masked}],"default":"groq"|null}
- POST /test and PUT "" body {provider:"groq|openai|anthropic|gemini", model, api_key, brand:"", fallback:false}
  -> {"ok":true}|{"ok":false,"error"} and {"saved":true}
- DELETE ?brand= -> {"deleted":true}
- GET /usage -> [{provider,model,customer_key,calls,succeeded,input_tokens,output_tokens,avg_latency_ms}]
A user's own LLM key may be typed into this form and sent once; never store it in the frontend.

## Other
GET /health -> {"ok":true}. Eval (only if ENABLE_EVAL_ENDPOINTS=true, not for the frontend):
POST /api/eval/conversations {awb,tms_api_key}, POST /api/eval/conversations/{id}/messages {text}.

## Backend environment variables
TMS_API_KEY, TMS_BASE_URL, ADMIN_TOKEN, GROQ_API_KEY, LLM_DEFAULT_MODEL, LLM_CONFIG_ENCRYPTION_KEY,
TENANT_TOKENS, TMS_TENANT, ALLOWED_ORIGINS, RATE_LIMIT_PER_MINUTE, ENABLE_EVAL_ENDPOINTS, POLL_TMS, POLL_BATCH,
POLL_MAX_OPEN, REMINDER_SECONDS, DB_PATH (see .env.example).
A Vercel rewrite proxying /api is an alternative to CORS, but then all users share one rate-limit bucket.
