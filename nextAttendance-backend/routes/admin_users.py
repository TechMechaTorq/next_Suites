from fastapi import APIRouter, HTTPException, Query, Body
from typing import Optional, Dict, Any, List
from models.user_model import users

router = APIRouter()

def _normalize_user_doc(u: Dict[str, Any]) -> Dict[str, Any]:
    """
    Ensure both fields are present for the UI:
      - allowReRegister: True means admin allows re-registration
      - registrationLocked: legacy inverse of allowReRegister (kept for compatibility)
    """
    # If DB already has allowReRegister, mirror registrationLocked accordingly.
    if "allowReRegister" in u:
        u["registrationLocked"] = bool(u.get("registrationLocked", not bool(u["allowReRegister"])))
    else:
        # Derive allowReRegister from legacy registrationLocked (default False)
        reg_locked = bool(u.get("registrationLocked", False))
        u["allowReRegister"] = not reg_locked
        u["registrationLocked"] = reg_locked
    return u


@router.get("/admin/users")
def list_users(
    # New UI-friendly params
    role: Optional[str] = Query(None, description="admin|teacher|student"),
    step: Optional[int] = Query(None, description="1 or 2 (2 == faceRegistered True)"),
    requiresNextAttendance: Optional[bool] = Query(None),

    # Backward-compat param names (older UI / tooling)
    step2: Optional[bool] = Query(None, description="True=faceRegistered, False=not registered"),
    requires: Optional[bool] = Query(None, description="alias of requiresNextAttendance"),
):
    """
    Returns users with consistent fields:
      userId, name, role, department, requiresNextAttendance, faceRegistered,
      registrationLocked, allowReRegister
    Accepts both old and new query parameter names.
    """
    q: Dict[str, Any] = {}
    if role:
        q["role"] = role

    # Face registration filter (step has priority, else step2)
    if step is not None:
        q["faceRegistered"] = bool(step == 2)
    elif step2 is not None:
        q["faceRegistered"] = bool(step2)

    # Requires filter (requiresNextAttendance has priority, else requires)
    if requiresNextAttendance is not None:
        q["requiresNextAttendance"] = bool(requiresNextAttendance)
    elif requires is not None:
        q["requiresNextAttendance"] = bool(requires)

    cur = users().find(
        q,
        {
            "_id": 0,
            "userId": 1,
            "name": 1,
            "role": 1,
            "department": 1,
            "requiresNextAttendance": 1,
            "faceRegistered": 1,
            "registrationLocked": 1,
            "allowReRegister": 1,  # may or may not exist in DB yet
        },
    )
    docs: List[Dict[str, Any]] = [ _normalize_user_doc(u) for u in cur ]
    return {"users": docs}


# --- Existing endpoints kept as-is (legacy) ---

@router.patch("/admin/users/{userId}/registration-lock")
def set_lock(userId: str, payload: Dict[str, Any] = Body(...)):
    """
    Legacy control: sets 'registrationLocked' directly.
    We also mirror 'allowReRegister' to keep UI consistent.
    """
    if "locked" not in payload or type(payload["locked"]) is not bool:
        raise HTTPException(400, "locked must be boolean")

    locked: bool = payload["locked"]
    res = users().find_one_and_update(
        {"userId": userId},
        {"$set": {"registrationLocked": locked, "allowReRegister": (not locked)}},
        return_document=True,
    )
    if not res:
        raise HTTPException(404, "User not found")
    return {
        "userId": userId,
        "registrationLocked": locked,
        "allowReRegister": (not locked),
    }


@router.patch("/admin/users/{userId}/requires")
def set_requires(userId: str, payload: Dict[str, Any] = Body(...)):
    """
    Legacy control: sets 'requiresNextAttendance'.
    """
    if "requires" not in payload or type(payload["requires"]) is not bool:
        raise HTTPException(400, "requires must be boolean")

    requires: bool = payload["requires"]
    res = users().find_one_and_update(
        {"userId": userId},
        {"$set": {"requiresNextAttendance": requires}},
        return_document=True,
    )
    if not res:
        raise HTTPException(404, "User not found")
    return {"userId": userId, "requiresNextAttendance": requires}


# --- New UI-friendly endpoint ---

@router.patch("/admin/users/{userId}/allow-re-register")
def set_allow_reregister(userId: str, payload: Dict[str, Any] = Body(...)):
    """
    New control for the UI:
      - allowReRegister = True/False
      - registrationLocked is kept as the inverse for compatibility
    """
    if "allow" not in payload or type(payload["allow"]) is not bool:
        raise HTTPException(400, "allow must be boolean")

    allow: bool = payload["allow"]
    res = users().find_one_and_update(
        {"userId": userId},
        {"$set": {"allowReRegister": allow, "registrationLocked": (not allow)}},
        return_document=True,
    )
    if not res:
        raise HTTPException(404, "User not found")

    return {
        "userId": userId,
        "allowReRegister": allow,
        "registrationLocked": (not allow),
    }
