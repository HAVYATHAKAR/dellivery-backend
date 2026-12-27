# Architecture

One FastAPI process with SQLite.

| File | Role |
|---|---|
| app/main.py | HTTP API, auth, background reminder/polling loop, static pages |
| app/agent.py | State machine; the only code that triggers TMS writes |
| app/nlu.py | Rules for intent, date, address, language; masking |
| app/llm.py | Only path to any LLM; key resolution, encryption, usage log |
| app/tms.py | Rate limit (26/min per key), retry, pagination, idempotency keys |
| app/reconcile.py | Decides from a shipment read whether an uncertain write landed |
| app/intake.py | Polls open NDRs |

States: AWAITING_DETAILS -> AWAITING_CONFIRMATION -> RESOLVED / NEEDS_OPS; also CLOSED, OPTED_OUT,
HUMAN_TAKEOVER. There is no separate INITIATED or PROCESSING state; an in-flight write is an `actions`
row with status `pending`.

**Writes.** Recorded as `pending` before sending. The client retries with the same idempotency key.
If the outcome is still unknown, the shipment is read: a match means `done`, anything else stays
`unknown` and goes to ops. A `pending` or `unknown` action is never sent again.

**LLM.** Used only to classify messages the rules cannot. It cannot return "yes", so it cannot give
consent. Replies are fixed templates (app/replies.py), not generated. Order: brand key, tenant key,
platform Groq key. A failing customer key does not fall back unless the customer enabled it.

**Tenants.** Settings access is by token. Webhook and polling conversations belong to `TMS_TENANT` and use
that tenant's (or brand's) key. Eval conversations have no tenant and always use the platform key. One
deployment serves one TMS account.
