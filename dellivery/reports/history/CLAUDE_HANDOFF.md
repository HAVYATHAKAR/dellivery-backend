> HISTORICAL. Superseded by reports/FINAL_BACKEND_COMPLETION_REPORT.md and reports/FINAL_HANDOFF.md.

# Handoff (26 Dec 2026)

State: 72 tests pass. Details in CLAUDE_COMPLETION_REPORT.md.

## Commands (Windows PowerShell, project folder)
    python -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    python -m pytest -q
    uvicorn app.main:app --env-file .env --workers 1
    python -m scripts.evaluate_samples path\to\sample_conversations.jsonl
    docker compose up --build

## Next
1. Back up your local `ndr.db`, then copy these files over your folder (keep your `.env` and db).
2. Rotate keys; set ADMIN_TOKEN in `.env`. Keep POLL_TMS=false.
3. DLVSFDB13B6F: open ops.html, load action = unknown, press "Re-read TMS" (GET only). It needs TMS_API_KEY for the
   same sandbox tenant. If it stays unknown, ask the TMS owner why POST reattempt returns 500. Do not resend.
4. Once any non-null `next_attempt` is seen, check its shape against app/reconcile.py.
5. Confirm the pincode response really has `serviceable` (app/agent.py).
6. Run the 300-sample evaluation. Expect possible changes: stricter consent, `no` after "still want it?".
7. Build Docker, deploy, then test eval endpoints on the live URL.
