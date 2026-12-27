# Final backend completion report (26 Dec 2026)

## Verdict
Stable enough to build a frontend against. NOT verified for production: no live TMS write, no Docker build,
nothing deployed, original 300 samples never re-run.

## This round
Baseline 133 reproduced; now 147 passed (1 third-party deprecation warning). Existing tests unchanged.
| File | Change and reason |
|---|---|
| scripts/verify_writeback.py | Verdict PASS/FAIL/UNKNOWN from read-back; a POST 200 alone never passes; read errors give UNKNOWN |
| app/main.py | CORS allowlist from ALLOWED_ORIGINS (off by default, "*" ignored) |
| app/nlu.py | "unsubscribe me" did not opt the customer out |
| .env.example | ALLOWED_ORIGINS |
| data/qa_synthetic.jsonl, scripts/run_qa.py, tests/test_closure.py | New QA set, runner, tests |
| reports/, README.md, docs/api.md | Consolidated; older reports moved to reports/history/ |
Frontend files untouched.

## Synthetic QA (NOT the original evaluation)
75 hand-written cases, rules only, no LLM, fake TMS. Written by the same author as the rules, so optimistic.
- First run: 71/75, 0 unwanted writes.
- After the one opt-out fix: 72/75, 0 unwanted writes (not independent for that case).
- By language after fix: en 31/33, hi 13/13, hinglish 16/17, ta 12/12.
Still failing (customer is asked again, nothing is written, not escalated):
"I have no idea what this package is", "maine ye order hi nahi kiya", "get me your manager".

## Known behaviour to decide on
The APP marks an action done when the TMS POST returns success, without a read-back. Only the verification script
reads back. Requiring read-back in the app now would turn every reattempt into "unknown" if next_attempt has a
different shape than assumed. Decide after a PASS from the script shows the real shape.

## Live integration
No live write (TMS unreachable here). Field shapes for next_attempt, RTO status and pincode are unconfirmed.
Reads and Groq were verified by you earlier, not in this session.

## Docker
No docker binary here and the image registry is unreachable. Not built. Configuration: /data volume, healthcheck,
POLL_TMS forced false, port on 127.0.0.1. local_smoke (no container) passes including restart.

## Security, still open
Rotate the old keys (high). Unmasked message storage; shared static tokens; chat id is the only customer
credential and appears in access logs; one admin sees all brands; rate limit is per process and per peer address.
