> HISTORICAL. Superseded by reports/FINAL_BACKEND_COMPLETION_REPORT.md and reports/FINAL_HANDOFF.md.

# Handoff (25 Dec, round 2)

## Run
See README.md.

## Added this round
Confirmation and opt-out safety fixes, reply-language switching, write reconciliation, webhook/polling
intake, ops release/filters/metrics/dashboard, browser chat, settings page with encrypted BYOK and four
provider adapters, docs, Docker files. 38 tests pass (fakes only).

## Blocked
The build environment could not reach the TMS sandbox or the pilot pack.

## Next
1. Run scripts/probe_tms.py  2. Fix field names (agent.find keys, intake.py, reconcile.py)
3. Rerun the 300-sample evaluation  4. Deploy  5. Test eval endpoints on the live URL

## Known gaps
- Reconciliation never retries; anything unconfirmed goes to ops.
- LLM only classifies unclear messages; replies are templates and details are extracted by rules.
- Eval conversations end on restart (TMS keys are held in memory only).
- Customer messages are stored unmasked; names are not masked.
- One process only. Ops and tenant auth are shared static tokens. Chat access is by secret link.
- No request-rate limit on this app's own endpoints.
