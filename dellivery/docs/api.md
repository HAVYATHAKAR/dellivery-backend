# API

| Method and path | Auth | Notes |
|---|---|---|
| POST /api/eval/conversations | ENABLE_EVAL_ENDPOINTS | `{awb, tms_api_key}` -> `{conversation_id, messages:[{text}]}` |
| POST /api/eval/conversations/{id}/messages | same | `{text}` -> `{messages:[{text}]}`, returns after write-back |
| GET /api/ops/shipments | X-Admin-Token | filters: awb, state, reason, brand, lang, outcome, action_status |
| GET /api/ops/conversations/{id} | X-Admin-Token | state, messages, actions, shipment timeline |
| POST .../takeover, .../release, .../messages | X-Admin-Token | release asks for confirmation again |
| GET /api/ops/metrics | X-Admin-Token | definitions in docs/discovery.md |
| POST /api/webhooks/ndr | X-Admin-Token | `{awb}`; needs TMS_API_KEY |
| GET, POST /api/chat/{id} | the unguessable id | browser chat |
| GET, PUT, DELETE /api/settings/llm; POST /test; GET /usage | X-Tenant-Token | key is never returned |
| GET /health | none | |

## Unresolved TMS writes (header `X-Admin-Token`)
- `POST /api/ops/conversations/{cid}/reconcile`: GET-only re-check; returns `{"status":"done"|"unknown"}`. Never resends.
- `POST /api/ops/conversations/{cid}/resolve` with `{"status":"done"|"failed"}`: records what an operator verified in the TMS.
- Both return 409 when there is no unresolved action. While one exists, new writes (except opt-out) for that AWB are blocked.


Full and current contract: reports/FRONTEND_INTEGRATION_GUIDE.md
