# Testing

    python -m pytest

Last run: 38 passed, 0 failed, 0 skipped. All use fake TMS and mocked LLM transports.

| | |
|---|---|
| Automated tests | passed |
| Server start and static pages | checked |
| Chat, ops takeover, settings save in Chromium against a fake TMS | checked |
| Live TMS sandbox | NOT verified |
| Live Groq, OpenAI, Gemini, Anthropic | NOT verified |
| 300-sample evaluation after this round's rule changes | NOT run |
| Docker build | NOT run (no Docker daemon) |

`reports/history/evaluation_summary.md` (300/300) predates the changes to opt-out, confirmation and language rules.
It was also tuned on those samples, so it overstates accuracy on unseen messages.

## Manual checklist (in order)
1. `python -m scripts.probe_tms`; compare printed shapes with app/agent.py, intake.py, reconcile.py.
2. Rerun the 300-sample script and review any new failures.
3. Eval API: start a conversation per NDR reason; confirm the write appears in the TMS.
4. In each of the four languages: reschedule, correct an address, try an invalid and an unserviceable pincode.
5. Switch to prepaid; refuse delivery; reply "please stop messaging me".
6. Answer a confirmation with "ok but not tomorrow": nothing must be written.
7. Set REMINDER_SECONDS=60, stay silent: one reminder, then NEEDS_OPS.
8. Restart the server mid-conversation in the browser chat and continue.
9. Force a lost write response: it must end `done` or `unknown`, never be applied twice.
10. Ops: filter, take over, send a message, release.
11. Settings: bad key (error shown), good key, replace, remove; check `/api/settings/llm/usage`.
