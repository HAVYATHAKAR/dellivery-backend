import sqlite3, os, time
SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations(id TEXT PRIMARY KEY, awb TEXT, brand TEXT, reason TEXT, lang TEXT,
 state TEXT, data TEXT, outcome TEXT, created REAL, resolved REAL, last_out REAL, reminded INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, cid TEXT, sender TEXT, text TEXT, at REAL);
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, awb TEXT, cid TEXT, type TEXT, detail TEXT, at REAL);
CREATE TABLE IF NOT EXISTS actions(key TEXT PRIMARY KEY, cid TEXT, awb TEXT, op TEXT, status TEXT, at REAL);
CREATE TABLE IF NOT EXISTS opt_outs(awb TEXT PRIMARY KEY, at REAL);
"""
def connect(path=None):
    db = sqlite3.connect(path or os.getenv("DB_PATH", "ndr.db"), check_same_thread=False, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    for column in ("tenant TEXT DEFAULT ''",):
        try: db.execute(f"ALTER TABLE conversations ADD COLUMN {column}")
        except sqlite3.OperationalError: pass  # already present
    db.executescript("""
CREATE TABLE IF NOT EXISTS llm_configs(tenant TEXT, brand TEXT, provider TEXT, model TEXT, secret BLOB,
 fallback INTEGER, last_error TEXT, PRIMARY KEY(tenant, brand));
CREATE TABLE IF NOT EXISTS llm_usage(id INTEGER PRIMARY KEY, tenant TEXT, provider TEXT, model TEXT,
 input_tokens INTEGER, output_tokens INTEGER, latency_ms INTEGER, ok INTEGER, customer_key INTEGER, at REAL);
""")
    return db

def event(db, awb, cid, type, detail=""):
    db.execute("INSERT INTO events(awb,cid,type,detail,at) VALUES(?,?,?,?,?)", (awb, cid, type, detail, time.time()))
