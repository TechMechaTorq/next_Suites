# routes/face.py
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, conlist
from models.user_model import users
import math

router = APIRouter()

# --------- Models ---------
class RegisterIn(BaseModel):
    userId: str
    embedding: conlist(float, min_length=128, max_length=2048)

class VerifyIn(BaseModel):
    userId: str
    embedding: conlist(float, min_length=128, max_length=2048)

class DeregisterIn(BaseModel):
    userId: str

# --------- Helpers ---------
def cosine_sim(a, b):
    if len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1e-9
    nb = math.sqrt(sum(y * y for y in b)) or 1e-9
    return dot / (na * nb)

THRESHOLD = 0.50  # tune as needed

# --------- Routes ---------
@router.post("/face/register")
def register_face(body: RegisterIn):
    u = users().find_one({"userId": body.userId})
    if not u:
        raise HTTPException(404, "User not found")

    face_registered = bool(u.get("faceRegistered", False))
    locked = bool(u.get("registrationLocked", False))

    # First-time OK; re-register only if admin unlocked
    if face_registered and locked:
        raise HTTPException(403, "Re-registration locked by admin")

    users().update_one(
        {"userId": body.userId},
        {"$set": {
            "faceEmbedding": body.embedding,
            "faceRegistered": True,
            "registrationLocked": True,   # auto-lock after (re)registration
            "allowReRegister": False      # auto-uncheck in Admin after success
        }}
    )
    return {"success": True}

@router.post("/face/deregister")
def deregister_face(body: DeregisterIn):
    u = users().find_one({"userId": body.userId})
    if not u:
        raise HTTPException(404, "User not found")

    users().update_one(
        {"userId": body.userId},
        {
            "$unset": {"faceEmbedding": ""},   # remove stored vector
            "$set": {"faceRegistered": False}
        }
    )
    return {"success": True, "userId": body.userId}

@router.post("/face/verify")
def verify_face(body: VerifyIn):
    u = users().find_one({"userId": body.userId})
    if not u:
        raise HTTPException(404, "User not found")
    if not bool(u.get("faceRegistered", False)) or not u.get("faceEmbedding"):
        raise HTTPException(403, "User has not completed face registration")

    score = cosine_sim(body.embedding, u["faceEmbedding"])
    match = score >= THRESHOLD

    user_info = {
        "userId": u["userId"],
        "name": u.get("name", ""),
        "role": str(u.get("role", "")).lower(),
        "requiresNextAttendance": bool(u.get("requiresNextAttendance", False)),
        "faceRegistered": True,
        "registrationLocked": bool(u.get("registrationLocked", False)),
    }
    return {"success": True, "match": match, "score": score, "user": user_info}
