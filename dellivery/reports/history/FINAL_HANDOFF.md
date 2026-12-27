> HISTORICAL. Superseded by reports/FINAL_BACKEND_COMPLETION_REPORT.md and reports/FINAL_HANDOFF.md.

# Final handoff (26 Dec 2026)
State: 133 tests pass; fake-TMS HTTP smoke passes. Open: live write-back, 300 samples, Docker build, staging.

## Commands (Windows PowerShell, project folder)
    .venv\Scripts\activate
    pip install -r requirements.txt
    python -m pytest -q                       # expect 133 passed
    python -m scripts.local_smoke             # expect 6 PASS; uses port 8799
    python -m scripts.verify_writeback        # sandbox: one reattempt after you type yes
    python -m scripts.evaluate_samples path\to\samples.jsonl
    docker compose up --build -d
    docker compose ps                         # wait for healthy
    curl.exe http://localhost:8000/health
    docker compose restart                    # conversations must still be listed; never use `down -v`

Before these: back up your folder and ndr.db, keep your .env, rotate keys, set ADMIN_TOKEN.

## Earlier incident, for the TMS owners
AWB DLVSFDB13B6F (NDR NDRS65F46784): POST reattempt (2026-12-28, evening, note "NDR agent") returned HTTP 500,
and again on a replay with the same Idempotency-Key. GET afterwards showed next_attempt null. Do not reuse it.

## Staging
Needs a private Docker host, persistent volume at /data, secrets as env vars, HTTPS or SSH tunnel.

## Recovery
An unclear write: re-run verify_writeback (read only once attempted) or use "Re-read TMS" in ops. Never resend by hand.
