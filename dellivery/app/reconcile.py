"""Decide from a shipment read whether a write landed. Only a positive match counts.

The live GET shipment exposes `next_attempt` (only ever seen as null, so its non-null shape is
unverified). The GET address was seen without `landmark`, so an address write then stays unknown:
matching the other fields could just be the old address. A mismatch is safe: the action stays `unknown`, goes to ops, and is never resent.
"""
def confirmed(shipment: dict, op: str, payload: dict) -> bool:
    s = shipment.get("shipment", shipment)
    def same(actual, expected):
        if not isinstance(actual, dict): return False
        return all(str(actual.get(k, "")).lower() == str(v).lower() for k, v in expected.items())
    if op == "reattempt":
        want = {k: payload[k] for k in ("date", "slot")}
        return any(same(s.get(k), want) for k in ("next_attempt", "reattempt"))
    if op == "address":
        return same(s.get("address"), payload)
    if op == "payment-mode":
        return str(s.get("payment_mode", "")).lower() == payload["mode"]
    if op == "rto":
        return str(s.get("status", "")).lower() in ("rto", "rto_confirmed", "rto_initiated")
    if op == "opt-out":
        return s.get("opted_out") is True
    return False
