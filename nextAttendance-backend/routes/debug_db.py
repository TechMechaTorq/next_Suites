# routes/debug_db.py
from fastapi import APIRouter
from datetime import datetime

from config.db import (
    get_database,            # primary (local-first) handle
    get_local_db,            # explicit local DB
    get_atlas_db_or_none,    # Atlas DB or None if offline
    which_backend,           # "atlas" if reachable else "local"
)

router = APIRouter(prefix="/debug", tags=["debug"])

COLLS = ["users", "subjects", "sessions", "attendances"]

def _counts(db):
    out = {}
    if db is None:
        return None
    for c in COLLS:
        try:
            out[c] = db[c].count_documents({})
        except Exception as e:
            out[c] = f"err: {e}"
    return out

@router.get("/db")
def debug_db():
    local = get_local_db()
    atlas = get_atlas_db_or_none()
    return {
        "using": "local",                  # app is local-first by design
        "atlasAvailable": bool(atlas),
        "target": which_backend(),         # "atlas" if reachable else "local"
        "localCounts": _counts(local),
        "atlasCounts": _counts(atlas),
        "time": datetime.utcnow().isoformat() + "Z",
    }

# Optional manual sync trigger (if sync service is present)
try:
    from services.sync.sync_service import sync_once
    @router.post("/sync-now")
    def sync_now():
        return sync_once()
except Exception:
    # If sync service isn't present, we just omit the endpoint
    pass
