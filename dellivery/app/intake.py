"""Polling intake: open one conversation per new open NDR. List item shape is an assumption."""
import logging, os
from .agent import find
from .tms import TMSError, TMSUnavailable

log = logging.getLogger("dellivery")

def poll(agent, tms):
    """At most POLL_BATCH new conversations per cycle, and none past POLL_MAX_OPEN waiting ones."""
    batch = int(os.getenv("POLL_BATCH", "5"))
    waiting = agent.db.execute("SELECT COUNT(*) FROM conversations WHERE state IN "
                               "('AWAITING_DETAILS','AWAITING_CONFIRMATION')").fetchone()[0]
    room = min(batch, int(os.getenv("POLL_MAX_OPEN", "100")) - waiting)
    created, failed = [], 0
    if room <= 0: return created
    for item in tms.list_ndrs():
        awb = find(item, "awb")
        if not awb or agent.db.execute("SELECT 1 FROM conversations WHERE awb=?", (awb,)).fetchone():
            continue
        try:
            created.append(agent.start(tms, awb, os.getenv("TMS_TENANT", ""))[0])
        except (LookupError, TMSError, TMSUnavailable) as e:  # one bad record must not stall intake
            failed += 1
            log.warning("intake skipped one record: %s", type(e).__name__)
        if len(created) >= room or failed >= batch: break
    log.info("intake created=%d failed=%d", len(created), failed)
    return created
