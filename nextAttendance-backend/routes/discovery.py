from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from datetime import datetime
from models.session_model import sessions
from models.user_model import users

router = APIRouter()

class SubmitIn(BaseModel):
    sessionId: str
    userId: str
    rollNo: str

@router.post("/attendance/submit")
def submit_attendance(body: SubmitIn):
    s = sessions().find_one({"sessionId": body.sessionId, "status":"active"})
    if not s: raise HTTPException(404, "Session not active")
    u = users().find_one({"userId": body.userId})
    if not u: raise HTTPException(404, "User not found")

    if any(x.get("userId")==body.userId for x in s.get("attendees", [])):
        return {"success": True, "duplicate": True}

    entry = {
        "userId": body.userId,
        "rollNo": body.rollNo,
        "name": u.get("name",""),
        "faceDetected": True,
        "at": datetime.utcnow()
    }
    sessions().update_one({"sessionId": body.sessionId}, {"$push": {"attendees": entry}})
    return {"success": True}
