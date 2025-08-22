# routes/attendance.py
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List

from config.db import db

router = APIRouter(prefix="/attendance", tags=["attendance"])

att_col = db["attendances"]
# Create a unique pair index once (ignore failure if exists)
try:
    att_col.create_index([("sessionId", 1), ("rollNo", 1)], unique=True)
except Exception:
    pass

class MarkIn(BaseModel):
    sessionId: str
    rollNo: str
    name: Optional[str] = ""
    userId: Optional[str] = None
    faceDetected: Optional[bool] = True
    at: Optional[datetime] = None

@router.post("/mark")
def mark_attendance(body: MarkIn):
    if not body.sessionId.strip():
        raise HTTPException(400, "sessionId required")
    if not body.rollNo.strip():
        raise HTTPException(400, "rollNo required")

    now = body.at or datetime.utcnow()
    doc = {
        "sessionId": body.sessionId,
        "rollNo": body.rollNo,
        "name": body.name or "",
        "userId": body.userId,
        "faceDetected": bool(body.faceDetected),
        "at": now,
    }
    # upsert on (sessionId, rollNo)
    att_col.update_one(
        {"sessionId": body.sessionId, "rollNo": body.rollNo},
        {"$setOnInsert": {"name": doc["name"], "userId": doc["userId"]},
         "$set": {"faceDetected": doc["faceDetected"], "at": doc["at"]}},
        upsert=True
    )
    return {"ok": True, "attendance": doc}

class BulkIn(BaseModel):
    items: List[MarkIn]

@router.post("/bulk")
def mark_bulk(payload: BulkIn):
    ok = 0
    for it in payload.items:
        try:
            mark_attendance(it)  # reuse logic
            ok += 1
        except Exception:
            pass
    return {"ok": True, "count": ok}
