"""Run on your machine: prints response SHAPES only (no customer data)."""
import json, httpx
B = "https://d2fx6o52qv8n2b.cloudfront.net"

def shape(v):
    if isinstance(v, dict): return {k: shape(x) for k, x in v.items()}
    if isinstance(v, list): return [shape(v[0])] if v else []
    return type(v).__name__

def call(method, path, **kw):
    for _ in range(5):
        r = httpx.request(method, B + path, timeout=15, **kw)
        if r.status_code < 500: break
    try: body = r.json()
    except ValueError: body = {}
    print(method, path.split("?")[0], r.status_code, json.dumps(shape(body)))
    return body

t = call("POST", "/v1/sandbox/tenants", json={"name": "havya-probe"})
key = t.get("api_key") or t.get("key") or input("Paste the key: ")
open(".env", "a").write(f"TMS_API_KEY={key}\n")
h = {"Authorization": f"Bearer {key}"}
new = call("POST", "/v1/sandbox/ndr", headers=h,
           json={"reason_code": "CUSTOMER_NOT_REACHABLE", "language": "en", "customer_name": "Test"})
call("GET", "/v1/ndr?status=open&page=1&per_page=2", headers=h)
awb = new.get("awb") or input("AWB from the sandbox: ")
call("GET", f"/v1/ndr?awb={awb}", headers=h)
call("GET", f"/v1/shipments/{awb}", headers=h)
call("GET", "/v1/pincodes/560038", headers=h)
call("GET", "/v1/pincodes/999999", headers=h)
