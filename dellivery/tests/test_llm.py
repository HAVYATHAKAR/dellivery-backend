import json
import httpx, pytest
from cryptography.fernet import Fernet
from app import llm, settings
from app.db import connect

REPLY = {"groq": {"choices": [{"message": {"content": "OK"}}]}, "openai": {"choices": [{"message": {"content": "OK"}}]},
         "anthropic": {"content": [{"text": "OK"}]}, "gemini": {"candidates": [{"content": {"parts": [{"text": "OK"}]}}]}}

@pytest.fixture(autouse=True)
def env(monkeypatch):
    monkeypatch.setenv("LLM_CONFIG_ENCRYPTION_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("GROQ_API_KEY", "platform-key")
    yield
    llm.transport = None

def mock(status=200, body=None):
    seen = []
    def handler(r):
        seen.append(r)
        return httpx.Response(status, json=body or {})
    llm.transport = httpx.MockTransport(handler)
    return seen

def add(db, tenant="t1", fallback=0, provider="openai"):
    db.execute("INSERT INTO llm_configs VALUES(?,'',?,'m',?,?,NULL)",
               (tenant, provider, llm.cipher().encrypt(b"customer-key"), fallback))

@pytest.mark.parametrize("provider", list(llm.PROVIDERS))
def test_adapters(provider):
    seen = mock(body=REPLY[provider])
    assert llm.call(provider, "m", "secret-key", "s", "u")[0] == "OK"
    assert "secret-key" not in str(seen[0].url) and "secret-key" in str(dict(seen[0].headers))

def test_customer_key_used_and_isolated():
    db = connect(":memory:"); add(db)
    seen = mock(body=REPLY["openai"])
    llm.classifier(db, "t1", "")("s", "u")
    assert seen[-1].headers["Authorization"] == "Bearer customer-key"
    for other in ("t2", ""):
        assert llm.config(db, other, "") is None

@pytest.mark.parametrize("status", [401, 429, 500])
def test_no_silent_fallback(status):
    db = connect(":memory:"); add(db)
    seen = mock(status)
    with pytest.raises(llm.LLMError): llm.classifier(db, "t1", "")("s", "u")
    assert len(seen) == 1
    assert "key" not in (db.execute("SELECT model FROM llm_configs").fetchone()[0])

def test_opted_in_fallback():
    db = connect(":memory:"); add(db, fallback=1)
    def handler(r):
        if "openai.com" in r.url.host: return httpx.Response(401, json={})
        return httpx.Response(200, json=REPLY["groq"])
    llm.transport = httpx.MockTransport(handler)
    assert llm.classifier(db, "t1", "")("s", "u") == "OK"

def test_stored_encrypted_and_never_returned(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    monkeypatch.setenv("TENANT_TOKENS", "tok1:t1,tok2:t2")
    db = connect(":memory:"); app = FastAPI(); app.include_router(settings.router(db)); web = TestClient(app)
    body = {"provider": "openai", "model": "test-model", "api_key": "sk-very-secret-value"}
    assert web.put("/api/settings/llm", json=body).status_code == 401
    assert web.put("/api/settings/llm", json=body, headers={"X-Tenant-Token": "tok1"}).status_code == 200
    assert b"very-secret" not in db.execute("SELECT secret FROM llm_configs").fetchone()[0]
    shown = web.get("/api/settings/llm", headers={"X-Tenant-Token": "tok1"}).text
    assert "very-secret" not in shown
    assert web.get("/api/settings/llm", headers={"X-Tenant-Token": "tok2"}).json()["configs"] == []
    web.delete("/api/settings/llm", headers={"X-Tenant-Token": "tok1"})
    assert db.execute("SELECT COUNT(*) FROM llm_configs").fetchone()[0] == 0
