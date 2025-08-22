from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from models.user_model import users
from passlib.hash import bcrypt

router = APIRouter()

class LoginIn(BaseModel):
    userId: str
    password: str

@router.post("/auth/login")
def login(body: LoginIn):
    u = users().find_one({"userId": body.userId})
    if not u:
        raise HTTPException(401, "Invalid credentials")
    hashed = u.get("passwordHash")
    if not hashed or not bcrypt.verify(body.password, hashed):
        raise HTTPException(401, "Invalid credentials")

    return {
        "success": True,
        "userId": u["userId"],
        "name": u.get("name",""),
        "role": str(u.get("role","")).lower(),
        "requiresNextAttendance": bool(u.get("requiresNextAttendance", False)),
        "faceRegistered": bool(u.get("faceRegistered", False)),
        "registrationLocked": bool(u.get("registrationLocked", False)),
    }
