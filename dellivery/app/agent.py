"""State machine. Only this file triggers TMS writes, and only after confirmation (except STOP)."""
import json, re, time, uuid
from datetime import datetime, timedelta, timezone
from . import llm, nlu
from .reconcile import confirmed
from .db import event
from .replies import reply, LANGS
from .tms import TMSError, TMSUnavailable, idempotency_key

IST = timezone(timedelta(hours=5, minutes=30))
HELLO = {"ADDRESS_ISSUE": "hello_address", "COD_NOT_READY": "hello_cod", "CUSTOMER_REFUSED": "hello_refused"}
OPEN = ("AWAITING_DETAILS", "AWAITING_CONFIRMATION")

def payload_for(op, data):
    """The exact TMS body for a confirmed proposal. Also used to reconcile it later."""
    if op == "reattempt": return {"date": data["date"], "slot": data["slot"], "note": "NDR agent"}
    if op == "address": return {k: data[k] for k in ("line1", "landmark", "city", "pincode")}
    if op == "payment-mode": return {"mode": "prepaid"}
    if op == "rto": return {"reason": "Customer refused"}
    return {}

OUTCOMES = {"reattempt": "reattempt", "address": "address_update", "payment-mode": "prepaid",
            "rto": "rto", "opt-out": "opt_out"}

def find(obj, key):
    """Response shapes are unconfirmed, so search nested JSON for a field."""
    if isinstance(obj, dict):
        if key in obj: return obj[key]
        obj = list(obj.values())
    if isinstance(obj, list):
        for v in obj:
            r = find(v, key)
            if r is not None: return r

class Agent:
    def __init__(self, db, now=lambda: datetime.now(IST)):
        self.db, self.now = db, now

    def say(self, c, key, x=""):
        text = reply(key, c["lang"], x)
        self.db.execute("INSERT INTO messages(cid,sender,text,at) VALUES(?,'agent',?,?)", (c["id"], text, time.time()))
        self.db.execute("UPDATE conversations SET last_out=? WHERE id=?", (time.time(), c["id"]))
        return [{"text": text}]

    def set(self, cid, **f):
        cols = ",".join(f"{k}=?" for k in f)
        self.db.execute(f"UPDATE conversations SET {cols} WHERE id=?", (*f.values(), cid))

    def get(self, cid):
        return self.db.execute("SELECT * FROM conversations WHERE id=?", (cid,)).fetchone()

    def start(self, tms, awb, tenant=""):
        ndr = tms.get_ndr(awb)
        reason = find(ndr, "reason_code")
        if not reason: raise LookupError("NDR not found")
        lang = find(ndr, "preferred_language")
        lang = lang if lang in LANGS else "en"
        cid = uuid.uuid4().hex
        self.db.execute("INSERT INTO conversations(id,awb,brand,reason,lang,state,data,created,tenant) VALUES(?,?,?,?,?,?,?,?,?)",
            (cid, awb, find(ndr, "brand"), reason, lang, "AWAITING_DETAILS",
             json.dumps({"city": find(ndr, "city")}), time.time(), tenant))
        event(self.db, awb, cid, "ndr_received", reason)
        if self.db.execute("SELECT 1 FROM opt_outs WHERE awb=?", (awb,)).fetchone():
            self.set(cid, state="OPTED_OUT")
            return cid, []
        event(self.db, awb, cid, "customer_contacted")
        return cid, self.say(self.get(cid), HELLO.get(reason, "hello_slot"))

    def write(self, tms, c, op, payload, outcome):
        key = idempotency_key(c["id"], c["awb"], op, payload)
        row = self.db.execute("SELECT status FROM actions WHERE key=?", (key,)).fetchone()
        status, result = row["status"] if row else None, {}
        # An unresolved write on this shipment (any conversation) blocks new ones. Opt-out always goes.
        if op != "opt-out" and self.db.execute("SELECT 1 FROM actions WHERE awb=? AND key!=? AND op!='opt-out' "
                                               "AND status IN ('pending','unknown')", (c["awb"], key)).fetchone():
            event(self.db, c["awb"], c["id"], "action_blocked", op)
            self.set(c["id"], state="NEEDS_OPS")
            return None
        if status in ("pending", "unknown"):  # earlier attempt may have landed: read, never resend
            status = self.reconcile(tms, c, op, payload)
        elif status != "done":
            self.db.execute("INSERT OR REPLACE INTO actions VALUES(?,?,?,?,'pending',?)", (key, c["id"], c["awb"], op, time.time()))
            event(self.db, c["awb"], c["id"], "action_initiated", op)
            try:
                result, status = tms.write(c["id"], c["awb"], op, payload), "done"
            except TMSUnavailable:
                status = self.reconcile(tms, c, op, payload)
            except TMSError:
                status = "failed"
        self.db.execute("UPDATE actions SET status=? WHERE key=?", (status, key))
        event(self.db, c["awb"], c["id"], op, status)
        if status == "done":
            self.set(c["id"], state="RESOLVED", outcome=outcome, resolved=time.time())
            return result
        self.set(c["id"], state="NEEDS_OPS")
        return None

    def reconcile(self, tms, c, op, payload):
        try:
            landed = confirmed(tms.shipment(c["awb"]), op, payload)
        except (TMSError, TMSUnavailable, AttributeError):
            landed = False
        if landed: event(self.db, c["awb"], c["id"], "action_reconciled", op)
        return "done" if landed else "unknown"

    def handle(self, tms, cid, text):
        c = self.get(cid)
        if not c: raise LookupError("conversation not found")
        self.db.execute("INSERT INTO messages(cid,sender,text,at) VALUES(?,'customer',?,?)", (cid, text, time.time()))
        event(self.db, c["awb"], cid, "customer_replied")
        if c["state"] == "OPTED_OUT": return []
        if self.db.execute("SELECT 1 FROM opt_outs WHERE awb=?", (c["awb"],)).fetchone():
            self.set(cid, state="OPTED_OUT")  # opted out through another conversation
            return []
        lang = nlu.language(text, c["lang"])
        if lang != c["lang"]:
            self.set(cid, lang=lang); c = self.get(cid)
        if nlu.has("stop", text):  # highest priority, also during human takeover
            self.db.execute("INSERT OR IGNORE INTO opt_outs VALUES(?,?)", (c["awb"], time.time()))
            self.write(tms, c, "opt-out", {}, "opt_out")
            self.set(cid, state="OPTED_OUT")
            return self.say(c, "stop")
        if c["state"] not in OPEN: return []
        if nlu.has("abuse", text):
            self.set(cid, state="CLOSED", outcome="close_politely")
            return self.say(c, "abuse")
        data = json.loads(c["data"])
        if nlu.has("discount", text): return self.say(c, "discount") + self.again(c, data)
        intent = next((k for k in ("unrecognized", "human", "refuse", "no", "yes", "prepaid") if nlu.has(k, text)), None)
        offset, slot = nlu.when(text)
        addr = nlu.address(text)
        if intent is None and offset is None and not slot and not addr:
            intent = nlu.llm_intent(text, llm.classifier(self.db, c["tenant"], c["brand"] or ""))
        if intent: event(self.db, c["awb"], cid, "intent_identified", intent)
        # Only a clear reason escalates. "other" (unclear) is simply asked again.
        if intent in ("unrecognized", "human"):
            outcome = "unrecognized_parcel" if intent == "unrecognized" else "human_requested"
            self.set(cid, state="NEEDS_OPS", outcome=outcome)
            event(self.db, c["awb"], cid, "needs_ops", outcome)
            return self.say(c, intent)
        no_day, no_slots = nlu.rejected(text)
        if no_day or no_slots:  # drop what was ruled out; any open proposal is now void
            if no_day and offset is None: data.pop("date", None)
            if data.get("slot") in no_slots and not slot: data.pop("slot")
            self.set(cid, data=json.dumps(data), state="AWAITING_DETAILS")
            c = self.get(cid)
            if offset is None and not slot and not addr: return self.say(c, "hello_slot")
        if c["state"] == "AWAITING_CONFIRMATION" and not addr and offset is None and not slot:
            if intent == "yes":
                event(self.db, c["awb"], cid, "customer_confirmed", data["op"])
                return self.execute(tms, c, data)
            if intent == "no":
                self.set(cid, state="AWAITING_DETAILS")
                return self.say(c, HELLO.get(c["reason"], "hello_slot"))
        if c["reason"] == "CUSTOMER_REFUSED" and c["state"] == "AWAITING_DETAILS" and offset is None and not slot:
            if intent == "yes": return self.say(c, "hello_slot")  # still wants it: ask when
            if intent == "no": return self.propose(c, data, "rto", "return the parcel / RTO")
        if intent == "refuse": return self.propose(c, data, "rto", "return the parcel / RTO")
        if intent == "abuse":
            self.set(cid, state="CLOSED", outcome="close_politely")
            return self.say(c, "abuse")
        if intent == "discount": return self.say(c, "discount") + self.again(c, data)
        if intent == "prepaid" or (intent == "yes" and c["reason"] == "COD_NOT_READY"):
            return self.propose(c, data, "payment-mode", "prepaid / online payment")
        if addr and (c["reason"] == "ADDRESS_ISSUE" or "line1" in addr):
            data.update(addr)
            self.set(cid, data=json.dumps(data))
            pin = data.get("pincode", "")
            try:
                ok = not pin or (len(pin) == 6 and self.serviceable(tms, pin))
            except TMSUnavailable:  # not the customer's fault: do not call the pincode invalid
                self.set(cid, state="NEEDS_OPS")
                event(self.db, c["awb"], cid, "needs_ops", "pincode_check_unavailable")
                return self.say(c, "failed")
            if not ok:
                data.pop("pincode"); self.set(cid, data=json.dumps(data), state="AWAITING_DETAILS")
                event(self.db, c["awb"], cid, "pincode_rejected")
                return self.say(c, "pin")
            if all(data.get(k) for k in ("line1", "landmark", "city", "pincode")):
                return self.propose(c, data, "address", f'{data["line1"]}, {data["landmark"]}, {data["city"]} {pin}')
            return self.say(c, "hello_address")
        if offset is not None or slot:
            if offset is not None:
                day = self.now().date() + timedelta(days=offset)
                if day.weekday() == 6:
                    data.pop("date", None)
                    self.set(cid, data=json.dumps(data), state="AWAITING_DETAILS")
                    return self.say(c, "date")
                data["date"] = day.isoformat()
            if slot: data["slot"] = slot
            self.set(cid, data=json.dumps(data))
            if data.get("date") and data.get("slot"):
                return self.propose(c, data, "reattempt", f'{data["date"]}, {data["slot"]}')
        if c["state"] == "AWAITING_CONFIRMATION" and not addr and offset is None and not slot:
            return self.again(c, data)  # never ask a different question while a proposal is open
        return self.say(c, HELLO.get(c["reason"], "hello_slot"))

    def serviceable(self, tms, pin):
        try:
            return find(tms.pincode(pin), "serviceable") is True
        except TMSError:
            return False

    def propose(self, c, data, op, summary):
        data["op"], data["summary"] = op, summary
        event(self.db, c["awb"], c["id"], "confirmation_requested", op)
        self.set(c["id"], data=json.dumps(data), state="AWAITING_CONFIRMATION")
        return self.say(c, "confirm", summary)

    def again(self, c, data):
        """Repeat the open proposal, so a later "yes" answers the last thing shown."""
        if c["state"] != "AWAITING_CONFIRMATION": return []
        if "summary" not in data:  # conversation saved by an older version
            self.set(c["id"], state="AWAITING_DETAILS")
            return self.say(c, HELLO.get(c["reason"], "hello_slot"))
        return self.say(c, "confirm", data["summary"])

    def execute(self, tms, c, data):
        op = data["op"]
        if op == "reattempt":
            day = datetime.fromisoformat(data["date"]).date()
            if not 0 <= (day - self.now().date()).days <= 3 or day.weekday() == 6:
                self.set(c["id"], state="AWAITING_DETAILS")
                return self.say(c, "date")
        payload = payload_for(op, data)
        x = {"reattempt": f'{data.get("date")} {data.get("slot")}', "address": data.get("pincode"),
             "payment-mode": "prepaid"}.get(op, "RTO")
        result = self.write(tms, c, op, payload, OUTCOMES[op])
        if result is None: return self.say(c, "failed")
        link = re.search(r'https?://[^"\s]+', json.dumps(result))
        return self.say(c, "done", x + (f" {link.group(0)}" if link else ""))

    def remind_due(self, after=1800):
        for c in self.db.execute(f"SELECT * FROM conversations WHERE state IN {OPEN} AND last_out<? "
            "AND awb NOT IN (SELECT awb FROM opt_outs) "
            "AND NOT EXISTS(SELECT 1 FROM messages m WHERE m.cid=conversations.id AND sender='customer')",
            (time.time() - after,)).fetchall():
            if c["reminded"]:
                self.set(c["id"], state="NEEDS_OPS", outcome="no_reply")
            else:
                self.set(c["id"], reminded=1)
                self.say(c, "remind")
                event(self.db, c["awb"], c["id"], "reminder_sent")
