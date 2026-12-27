> HISTORICAL. Superseded by reports/FINAL_BACKEND_COMPLETION_REPORT.md and reports/FINAL_HANDOFF.md.

# Final engineering report (26 Dec 2026)

## Summary
87 tests pass (72 reproduced first). Two more consent defects fixed, rate limit and eval default added, and a
single-send write-back script prepared. NOT done: live write-back, 300-sample evaluation, Docker build, deployment.
Not production ready.

## Initial condition
The previous fixed archive: 72 passed, compiles. The working copy on your machine was not available to me.

## Changes
| File | Change and reason |
|---|---|
| app/nlu.py, app/agent.py | A rejected slot was booked ("not morning, tomorrow evening" gave morning; "not evening" then "yes" booked evening). Rejected days/slots are now dropped. "isn't my parcel/order" now escalates |
| app/main.py | Rate limit: 120 writes/min per peer; 20 bad tokens/min blocks that peer |
| .env.example, docker-compose.yml | Eval off by default; POLL_TMS forced false; port bound to 127.0.0.1; restart policy |
| .dockerignore, .gitignore | Exclude .venv, caches, evidence |
| scripts/evaluate_samples.py | Adds false-positive/false-negative write counts |
| scripts/verify_writeback.py (new) | One fresh NDR, one confirmed reattempt sent once, read-back, evidence |
| tests/test_final.py (new) | 15 cases for the above |
| reports/ | This report and FINAL_HANDOFF.md |

No files deleted. Unchanged: db, llm, settings, tms, reconcile, replies, intake, frontend, Dockerfile, requirements,
existing tests. No defect found in them that could be fixed without new evidence.

## TMS write-back
No attempt made: this environment cannot resolve the TMS host. No POST was sent; DLVSFDB13B6F untouched.
The script is tested against a mock only (200 and 500). Its evidence folder is where real proof will appear.

## Reconciliation
reattempt checks next_attempt (non-null shape still unobserved; mismatch stays unknown). Address stays unknown
when GET omits landmark. Payment mode, RTO status names and opted_out are unverified against live successful writes.

## 300-sample evaluation
Blocked: the dataset (the .jsonl passed to scripts/evaluate_samples.py, earlier called
sample_conversations.jsonl) is in neither archive. The runner was smoke tested on one made-up line, which is not an
evaluation. Gold labels hold actions, so separate intent accuracy is not measurable with this runner.

## Adversarial probe (rules only, after fixes)
Pass: not tomorrow, never ordered, isn't my parcel, stop messaging, speak to a human, not evening, repeated yes.
"I already gave my address": repeats the proposal, does not escalate (gap).
FAIL, not fixed: "sure, like you delivered last time", "ok whatever", "haan haan bilkul, pichli baar jaisa" are
accepted as consent because a leading yes-word counts. A whole-message rule would be stricter but may reject real
confirmations; decide with the dataset. Recommended before real customers.

## Docker and staging
No Docker or hosting access here. Compose file parses as YAML; app starts with uvicorn, /health and ops metrics
respond. Image build, health check in container, volume persistence, live Groq/TMS: NOT verified.

## Security
| Severity | Gap | Remedy |
|---|---|---|
| High | Keys in the earlier .env | Rotate |
| Medium | Messages stored unmasked, names not masked before the LLM | Mask at storage/LLM boundary, set retention |
| Medium | Shared static admin/tenant tokens; webhook reuses admin token | Per-user auth, separate signed webhook secret |
| Medium | Chat id is the only credential and appears in access logs | Expiring links; --no-access-log or log filtering |
| Low | One ops admin sees all brands; BYOK decrypt key is one env secret | Tenant-scoped ops, secret manager |
No new directly exploitable critical flaw found in this limited review (not a penetration test).

Rate limit limits: per process, resets on restart; behind a proxy all users share one address, so raise the value
or limit at the proxy. Graders sending many turns need a higher RATE_LIMIT_PER_MINUTE.
