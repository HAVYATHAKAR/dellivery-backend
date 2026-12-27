"""BYOK settings API. The tenant comes from the access token, never from the request."""
import os, secrets
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from . import llm

def tenant(x_tenant_token: str = Header("")):
    for pair in os.getenv("TENANT_TOKENS", "").split(","):
        token, _, name = pair.strip().partition(":")
        if token and name and secrets.compare_digest(x_tenant_token.encode(), token.encode()):
            return name
    raise HTTPException(401)

class Config(BaseModel):
    provider: str = Field(pattern="^(groq|openai|anthropic|gemini)$")
    model: str = Field(pattern=r"^[\w.\-/:]{2,100}$")
    api_key: str = Field(min_length=8, max_length=400)
    brand: str = ""
    fallback: bool = False

def test_key(body):
    try: llm.call(body.provider, body.model, body.api_key, "Reply with OK.", "ping")
    except llm.LLMError as e: return {"ok": False, "error": str(e)}
    return {"ok": True}

def router(db):
    r = APIRouter(prefix="/api/settings/llm")

    @r.get("")
    def show(t: str = Depends(tenant)):
        rows = db.execute("SELECT brand,provider,model,fallback,last_error FROM llm_configs WHERE tenant=?", (t,))
        return {"configs": [{**dict(x), "api_key": "••••••••"} for x in rows],
                "default": "groq" if os.getenv("GROQ_API_KEY") else None}

    @r.post("/test")
    def test(body: Config, t: str = Depends(tenant)):
        return test_key(body)

    @r.put("")
    def save(body: Config, t: str = Depends(tenant)):
        try: secret = llm.cipher().encrypt(body.api_key.encode())
        except (llm.LLMError, ValueError): raise HTTPException(503, "encryption key missing or invalid")
        db.execute("INSERT OR REPLACE INTO llm_configs VALUES(?,?,?,?,?,?,NULL)",
                   (t, body.brand, body.provider, body.model, secret, int(body.fallback)))
        return {"saved": True}

    @r.delete("")
    def remove(brand: str = "", t: str = Depends(tenant)):
        db.execute("DELETE FROM llm_configs WHERE tenant=? AND brand=?", (t, brand))
        return {"deleted": True}

    @r.get("/usage")
    def usage(t: str = Depends(tenant)):
        rows = db.execute("SELECT provider,model,customer_key,COUNT(*) calls,SUM(ok) succeeded,SUM(input_tokens) input_tokens,"
                          "SUM(output_tokens) output_tokens,ROUND(AVG(latency_ms)) avg_latency_ms FROM llm_usage "
                          "WHERE tenant=? GROUP BY 1,2,3", (t,))
        return [dict(x) for x in rows]
    return r
