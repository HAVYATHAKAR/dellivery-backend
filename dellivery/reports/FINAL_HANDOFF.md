# Final handoff (26 Dec 2026)
147 tests pass; synthetic QA 72/75 with 0 unwanted writes; fake-TMS smoke passes. Backend not deployed.

## Commands (Windows PowerShell, project folder; keep your .env and ndr.db, back them up first)
    .venv\Scripts\activate
    pip install -r requirements.txt
    python -m pytest -q
    python -m scripts.run_qa
    python -m scripts.local_smoke
    uvicorn app.main:app --env-file .env --port 8000     # for frontend development

## Remaining, in order
1. Rotate Groq and TMS keys; set a long ADMIN_TOKEN.
2. python -m scripts.verify_writeback   (one reattempt after you type yes). Exit 0 PASS, 1 FAIL, 2 UNKNOWN.
   Re-running only reads. Do not delete writeback_evidence/state.json. Never reuse DLVSFDB13B6F.
3. docker compose up --build -d ; docker compose ps (healthy) ; curl.exe http://localhost:8000/health ;
   docker compose restart ; check ops still lists conversations ; docker compose exec app printenv POLL_TMS
   (expect false). Never `docker compose down -v`.
4. Before connecting Vercel: choose a host with HTTPS and a volume at /data, set ALLOWED_ORIGINS.

## Earlier TMS incident
DLVSFDB13B6F / NDRS65F46784: reattempt 2026-12-28 evening returned HTTP 500 twice (same Idempotency-Key);
next_attempt stayed null.
