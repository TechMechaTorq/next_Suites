# services/sync/sync_service.py
import os, threading, time, logging
from datetime import datetime
from pymongo.errors import PyMongoError

from config.db import get_local_db, get_atlas_db_or_none

log = logging.getLogger("sync")
if not log.handlers:
    import sys
    h = logging.StreamHandler(sys.stdout)
    h.setFormatter(logging.Formatter("[sync] %(levelname)s: %(message)s"))
    log.addHandler(h)
log.setLevel(logging.INFO)

# Collections and their "keys" used to identify a logical document
# We prefer logical keys where _id may differ (e.g., attendances).
COLL_KEYS = {
    "users":       ["_id"],                 # you restored from Atlas -> ids match
    "subjects":    ["_id"],                 # string _id in your data
    "sessions":    ["_id"],                 # stringified ObjectId, consistent
    "attendances": ["sessionId", "rollNo"], # logical PK (unique index exists)
}

COLLS = list(COLL_KEYS.keys())
INTERVAL_SEC = int(os.getenv("SYNC_INTERVAL_SEC", "30"))

_started = False

def _now_iso():
    return datetime.utcnow().isoformat() + "Z"

def _mtime(doc):
    """
    Comparable 'modified at' value.
    We expect routes to set updatedAt on writes; otherwise we fallback.
    """
    for k in ("updatedAt", "startedAt", "createdAt"):
        v = doc.get(k)
        if isinstance(v, datetime):
            return v.timestamp()
        if isinstance(v, str):
            try:
                # very lenient ISO parse
                return datetime.fromisoformat(v.replace("Z", "").split("+")[0]).timestamp()
            except Exception:
                continue
    return 0.0

def _key_query(doc, key_fields):
    q = {}
    for f in key_fields:
        if f not in doc:
            return None
        q[f] = doc[f]
    return q

def _upsert_if_newer(src_doc, dst_coll, key_fields):
    """
    Upsert into dst_coll using 'key_fields' (logical PK) if src_doc is newer.
    Returns 1 if an upsert/replace happened, else 0.
    """
    q = _key_query(src_doc, key_fields)
    if not q:
        return 0
    dst_doc = dst_coll.find_one(q)
    if dst_doc is None:
        dst_coll.replace_one(q, src_doc, upsert=True)
        return 1

    src_t = _mtime(src_doc)
    dst_t = _mtime(dst_doc)
    if src_t > dst_t:
        dst_coll.replace_one(q, src_doc, upsert=True)
        return 1
    # If equal or older, do nothing (prevents ping-pong)
    return 0

def _sync_direction(src_db, dst_db, label):
    """
    Copy newer docs from src -> dst for each collection.
    Note: this scans the whole collection. Fine for small data.
    """
    total = 0
    for name in COLLS:
        s = src_db[name]
        d = dst_db[name]
        key_fields = COLL_KEYS[name]
        moved = 0
        try:
            for doc in s.find({}):
                moved += _upsert_if_newer(doc, d, key_fields)
        except Exception as e:
            log.warning(f"{label} {name}: {e}")
        total += moved
        log.info(f"{label} {name}: upserts={moved}")
    return total

def sync_once():
    """
    Pull Atlas -> Local, then Push Local -> Atlas (two-way).
    Only runs if Atlas is reachable.
    """
    local = get_local_db()
    atlas = get_atlas_db_or_none()
    if atlas is None:
        log.info("atlas offline; skip sync")
        return {"ok": False, "reason": "atlas_offline"}

    log.info("sync start")
    pulled = _sync_direction(atlas, local, "pull")
    pushed = _sync_direction(local, atlas, "push")
    try:
        local["__sync_state"].update_one(
            {"_id": "last"},
            {"$set": {"lastRunAt": _now_iso(), "pulled": pulled, "pushed": pushed}},
            upsert=True,
        )
    except PyMongoError as e:
        log.warning(f"record sync state failed: {e}")
    log.info(f"sync done: pulled={pulled} pushed={pushed}")
    return {"ok": True, "pulled": pulled, "pushed": pushed}

def _loop():
    # tiny delay to let app boot
    time.sleep(2)
    while True:
        try:
            sync_once()
        except Exception as e:
            log.warning(f"sync error: {e}")
        time.sleep(INTERVAL_SEC)

def start_sync_thread():
    """
    Start background sync if SYNC_ENABLED=true (default).
    """
    global _started
    if _started or os.getenv("SYNC_ENABLED", "true").lower() != "true":
        return
    th = threading.Thread(target=_loop, name="db-sync", daemon=True)
    th.start()
    _started = True
    log.info("sync thread started")