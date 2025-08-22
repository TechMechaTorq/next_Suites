# routes/sync.py
from fastapi import APIRouter
from config.db import which_backend, get_local_db, get_atlas_db_or_none
from services.sync.sync_service import sync_once

router = APIRouter(prefix="/sync", tags=["sync"])

@router.get("/status")
def status():
    local = get_local_db()
    state = local["__sync_state"].find_one({"_id": "last"}) or {}
    return {
        "activeBackend": which_backend(),   # "local" | "atlas" just informative
        "atlasReachable": bool(get_atlas_db_or_none()),
        "last": state
    }

@router.post("/run")
def run_now():
    return sync_once()
