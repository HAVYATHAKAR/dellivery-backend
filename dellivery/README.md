# Dellivery NDR Rescue

Contacts customers after a failed delivery, agrees a resolution, and writes it back to the TMS.

**Status:** TMS reads and Groq calls verified live (reported by the owner). TMS write-back is NOT verified:
the one live reattempt returned HTTP 500 and is still unknown. See reports/FINAL_HANDOFF.md.

## Run

    python -m venv .venv
    source .venv/bin/activate            # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    cp .env.example .env                 # then fill it in
    python -m scripts.probe_tms          # creates a sandbox tenant, prints response shapes
    uvicorn app.main:app --env-file .env --workers 1

The SQLite database is created on first start. Open http://localhost:8000 (health: `/health`).

    python -m pytest
    python -m scripts.evaluate_samples path/to/sample_conversations.jsonl
    docker compose up --build            # not verified, see docs/testing.md

## Docs
[Discovery](docs/discovery.md) · [Architecture](docs/architecture.md) · [API](docs/api.md) ·
[Testing](docs/testing.md) · [Requirements](docs/requirement_matrix.md) · [Handoff](reports/FINAL_HANDOFF.md)
