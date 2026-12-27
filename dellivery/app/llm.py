"""All LLM calls go through here: provider adapters, key resolution, encrypted BYOK, usage log."""
import os, time
import httpx
from cryptography.fernet import Fernet, InvalidToken

DEFAULT_GROQ_MODEL = "llama-3.3-70b-versatile"

def _openai_style(url):
    def build(key, model, system, user):
        return url, {"Authorization": f"Bearer {key}"}, {"model": model, "temperature": 0,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    def parse(j):
        u = j.get("usage", {})
        return j["choices"][0]["message"]["content"], u.get("prompt_tokens"), u.get("completion_tokens")
    return build, parse

def _anthropic_build(key, model, system, user):
    return ("https://api.anthropic.com/v1/messages", {"x-api-key": key, "anthropic-version": "2023-06-01"},
            {"model": model, "max_tokens": 200, "system": system, "messages": [{"role": "user", "content": user}]})

def _anthropic_parse(j):
    u = j.get("usage", {})
    return j["content"][0]["text"], u.get("input_tokens"), u.get("output_tokens")

def _gemini_build(key, model, system, user):
    return (f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            {"x-goog-api-key": key},
            {"systemInstruction": {"parts": [{"text": system}]}, "contents": [{"role": "user", "parts": [{"text": user}]}]})

def _gemini_parse(j):
    u = j.get("usageMetadata", {})
    return j["candidates"][0]["content"]["parts"][0]["text"], u.get("promptTokenCount"), u.get("candidatesTokenCount")

PROVIDERS = {
    "groq": _openai_style("https://api.groq.com/openai/v1/chat/completions"),
    "openai": _openai_style("https://api.openai.com/v1/chat/completions"),
    "anthropic": (_anthropic_build, _anthropic_parse),
    "gemini": (_gemini_build, _gemini_parse),
}
transport = None  # tests replace this with httpx.MockTransport

class LLMError(Exception):
    pass

def cipher() -> Fernet:
    key = os.getenv("LLM_CONFIG_ENCRYPTION_KEY")
    if not key: raise LLMError("LLM_CONFIG_ENCRYPTION_KEY is not set")
    return Fernet(key.encode())

def call(provider, model, key, system, user):
    """Returns (text, input_tokens, output_tokens). Errors never include the key or prompt."""
    build, parse = PROVIDERS[provider]
    url, headers, body = build(key, model, system, user)
    try:
        with httpx.Client(timeout=8, transport=transport) as http:
            r = http.post(url, headers=headers, json=body)
        if r.status_code >= 400:
            reason = {401: "invalid key", 403: "invalid key", 429: "quota or rate limit"}.get(r.status_code, "provider error")
            raise LLMError(f"{reason} (HTTP {r.status_code})")
        return parse(r.json())
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as e:
        raise LLMError(f"provider unreachable or bad response ({type(e).__name__})") from None

def config(db, tenant, brand):
    """Brand config, then tenant config. Requests without a tenant never read BYOK rows."""
    if not tenant: return None
    for b in ([brand, ""] if brand else [""]):
        row = db.execute("SELECT * FROM llm_configs WHERE tenant=? AND brand=?", (tenant, b)).fetchone()
        if row: return row

def _run(db, tenant, provider, model, key, customer, system, user):
    start, ok, tokens = time.time(), 0, (None, None)
    try:
        text, *tokens = call(provider, model, key, system, user)
        ok = 1
        return text
    finally:
        db.execute("INSERT INTO llm_usage(tenant,provider,model,input_tokens,output_tokens,latency_ms,ok,customer_key,at)"
                   " VALUES(?,?,?,?,?,?,?,?,?)", (tenant, provider, model, *tokens,
                   int((time.time() - start) * 1000), ok, int(customer), time.time()))

def classifier(db, tenant, brand):
    """Returns fn(system, user) -> text, or None when no provider is configured."""
    row, default = config(db, tenant, brand), os.getenv("GROQ_API_KEY")
    def use_default(system, user):
        return _run(db, tenant, "groq", os.getenv("LLM_DEFAULT_MODEL") or DEFAULT_GROQ_MODEL, default, False, system, user)
    if row is None:
        return use_default if default else None
    def use_customer(system, user):
        where = (row["tenant"], row["brand"])
        try:
            key = cipher().decrypt(row["secret"]).decode()
            text = _run(db, tenant, row["provider"], row["model"], key, True, system, user)
            db.execute("UPDATE llm_configs SET last_error=NULL WHERE tenant=? AND brand=?", where)
            return text
        except (LLMError, InvalidToken, ValueError) as e:
            db.execute("UPDATE llm_configs SET last_error=? WHERE tenant=? AND brand=?", (str(e) or "cannot decrypt", *where))
            if row["fallback"] and default: return use_default(system, user)  # only if the customer opted in
            raise LLMError("customer provider failed") from None
    return use_customer
