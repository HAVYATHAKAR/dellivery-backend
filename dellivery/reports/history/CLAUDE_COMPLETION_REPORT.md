> HISTORICAL. Superseded by reports/FINAL_BACKEND_COMPLETION_REPORT.md and reports/FINAL_HANDOFF.md.

# Completion report (26 Dec 2026)

## Summary
Fixed consent, escalation, intake and reconciliation defects. Tests: 39 passed before, 72 passed after (1 third-party
deprecation warning). TMS write-back is still NOT verified. Not deployed. Not production ready.

## Condition on arrival
No Git repository in the archive. 39 tests passed. Already present and kept: pagination `data` fix, `unrecognized`
intent and replies, deterministic API test date, Groq config (in `.env`).

## Corrections and why
| Before | After |
|---|---|
| Unclear message after a proposal asked a different question ("Do you still want it?"); "yes" then sent RTO | The open proposal is repeated |
| "okay what time exactly?" counted as consent and wrote a reattempt | Questions/hedges are not consent; `yes` needs a whole word |
| "not tomorrow" proposed tomorrow | Rejected day is dropped and asked again |
| Sunday/invalid-pincode change left the old proposal open | Proposal is closed |
| Curly apostrophe missed "don’t message me" / "didn’t order" | Normalised |
| Every LLM `other` escalated as unrecognized parcel | Only `unrecognized` and new `human` escalate; `other` is re-asked |
| No route for "talk to a human" | NEEDS_OPS, `human_requested` |
| "Do you still want it?": yes/no looped | yes asks for a time; no proposes RTO (still needs confirmation) |
| Another conversation on the same AWB could write despite an unresolved write or opt-out | Blocked |
| 4xx on a retry after 5xx marked the write `failed` | Stays `unknown` |
| Pincode service outage returned HTTP 502 to the customer turn | Ops escalation |
| Reconcile read `reattempt`; live field is `next_attempt` | Reads both, positive match only |
| Unknown actions could not be re-checked or closed | reconcile/resolve endpoints and dashboard buttons |
| Polling could open ~2,001 conversations | POLL_BATCH=5, POLL_MAX_OPEN=100, bad record skipped |
| Webhook duplicate check ran outside the lock; takeover/release could race a turn | Under the lock |
| Tamil unrecognized reply ended with a Devanagari danda | Fixed |

## Left unchanged
- `db.py`: no schema change needed. `llm.py`, `settings.py`: no defect fixed; existing tests pass. Model unchanged.
- Idempotency key, retry count, rate limit (26/min), API response shapes of existing endpoints.
- Address reconciliation: GET did not show `landmark`, so matching other fields could be the old address. Stays `unknown`.
- Starlette warning: comes from the installed FastAPI/Starlette test client; not worth a dependency change now.

## Verification labels
- Implemented + unit tested (fakes/mock transport): everything in the table except the lock changes and the
  dashboard buttons, which have no dedicated test.
- Live sandbox verified (by the owner, earlier; not re-run here): TMS auth, reads, pagination; Groq call.
- Live sandbox verified this session: nothing.
- Production verified: nothing.
- Blocked externally: TMS write (HTTP 500), non-null `next_attempt` shape, Docker build (no Docker here).

## Evaluation
The 300-sample file is not in the archive, so it was NOT re-run. `evaluation_summary.md` is stale; do not quote 300/300.
Accuracy, per-language and false-positive rates are therefore unmeasured. Adversarial cases are in `tests/test_audit.py`;
they were written alongside the fixes, so they are regression checks, not evidence of generalisation.

## Security (open)
- `.env` with API keys was inside the uploaded zip: rotate the Groq and TMS keys.
- Customer messages stored unmasked (ops and address extraction need them); names not masked before the LLM.
- Shared static admin/tenant tokens; no request rate limit; chat access by secret link.
- `ENABLE_EVAL_ENDPOINTS=true` is the example default: turn off outside grading.
- Container runs as root (changing it could break an existing data volume).

## Other limits
One process only; all turns share one lock, so a slow TMS stalls everyone. Eval TMS keys are lost on restart.
Opt-out is per AWB, not per phone. Times in replies are in English; rules cover only listed phrasings.

## Run and test
See CLAUDE_HANDOFF.md.
