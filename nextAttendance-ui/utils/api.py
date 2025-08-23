import os, requests, json
from typing import Any, Dict, List, Optional

BASE_URL = os.getenv("NA_API") or "http://127.0.0.1:8010"
print(f"[UI] Using NA_API = {BASE_URL}")

# ----------------- helpers -----------------
def _json(r: requests.Response):
    r.raise_for_status()
    try:
        return r.json()
    except ValueError:
        txt = r.text.strip()
        try:
            return json.loads(txt)
        except Exception:
            return {"ok": False, "raw": txt}

def _try_parse_json_str(s: str):
    try:
        return json.loads(s)
    except Exception:
        return None

def get_user(user_id: str) -> Dict[str, Any]:
    """
    Try common endpoints to fetch a full user object by userId.
    Falls back to a minimal dict so the UI can still route.
    """
    for path in (f"/user/{user_id}", f"/users/{user_id}", f"/admin/user/{user_id}"):
        try:
            resp = _json(requests.get(f"{BASE_URL}{path}", timeout=8))
            if isinstance(resp, dict) and resp.get("userId"):
                return resp
            if isinstance(resp, dict) and isinstance(resp.get("user"), dict):
                return resp["user"]
            if isinstance(resp, list) and resp:
                if isinstance(resp[0], dict) and resp[0].get("userId") == user_id:
                    return resp[0]
        except Exception:
            pass
    return {"userId": user_id}

def _as_user(obj: Any) -> Dict[str, Any]:
    """
    Normalize backend shapes to a user dict:
      - {"user": {...}}, {"data": {...}}, {...} (inline)
      - JSON-string or plain userId string -> fetch details
    """
    if isinstance(obj, dict):
        if isinstance(obj.get("user"), dict):     return obj["user"]
        if isinstance(obj.get("data"), dict) and obj["data"].get("userId"): return obj["data"]
        if obj.get("userId") and obj.get("role"): return obj
        if obj.get("userId"): return get_user(obj["userId"])
    if isinstance(obj, str):
        parsed = _try_parse_json_str(obj)
        if parsed:
            return _as_user(parsed)
        return get_user(obj)
    raise ValueError(f"Could not normalize user payload: {obj}")

# ----------------- Auth -----------------
def login(user_id: str, password: str) -> Dict[str, Any]:
    resp = _json(requests.post(
        f"{BASE_URL}/auth/login",
        json={"userId": user_id, "password": password},
        timeout=12
    ))
    return _as_user(resp)

# ----------------- Face -----------------
def face_register(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    payload: {"userId": "...", "embedding": [floats...]}
    Accepts {"ok": true} OR {"success": true}
    """
    resp = _json(requests.post(
        f"{BASE_URL}/face/register",
        json=payload,
        timeout=30
    ))
    if isinstance(resp, dict) and "ok" not in resp and "success" in resp:
        resp = {"ok": bool(resp.get("success")), **{k: v for k, v in resp.items() if k != "success"}}
    return resp

def face_verify(user_id: str, embedding: List[float]) -> Dict[str, Any]:
    resp = _json(requests.post(
        f"{BASE_URL}/face/verify",
        json={"userId": user_id, "embedding": embedding},
        timeout=15
    ))
    out = dict(resp) if isinstance(resp, dict) else {"raw": resp}
    try:
        out["user_norm"] = _as_user(resp)
    except Exception:
        pass
    return out

def deregister_user(user_id: str):
    """
    Admin action: mark face as NOT registered (clear embedding server-side).
    Endpoint expected from your updated face.py: POST /face/deregister
    """
    return _json(requests.post(
        f"{BASE_URL}/face/deregister",
        json={"userId": user_id},
        timeout=12
    ))

# Backward-compatible alias if any code still calls this name
def deregister_face(user_id: str):
    return deregister_user(user_id)

# ----------------- Admin -----------------
def get_admin_users(
    role: Optional[str] = None,
    step: Optional[int] = None,
    requiresNextAttendance: Optional[bool] = None,
    faceRegistered: Optional[bool] = None,
):
    """
    Optional filters as query params; map to your backend:
      - step -> step2 (bool): 2 -> true, 1 -> false
      - requiresNextAttendance -> requires
      - faceRegistered -> step2 (overrides step if both given)
    Returns a plain list of user dicts.
    """
    params = {}
    if role is not None:
        params["role"] = role

    # Map "step" to backend "step2" bool
    if step is not None:
        if int(step) == 2:
            params["step2"] = "true"
        elif int(step) == 1:
            params["step2"] = "false"

    # Explicit faceRegistered overrides step mapping
    if faceRegistered is not None:
        params["step2"] = str(bool(faceRegistered)).lower()

    # Map requiresNextAttendance -> requires
    if requiresNextAttendance is not None:
        params["requires"] = str(bool(requiresNextAttendance)).lower()

    resp = _json(requests.get(f"{BASE_URL}/admin/users", params=params or None, timeout=15))
    users = resp.get("users") if isinstance(resp, dict) else resp
    if not isinstance(users, list):
        users = []

    # client-side filter as safety
    def _derive_step(u):
        return 2 if u.get("faceRegistered") else 1

    def _ok(u):
        if role is not None and str(u.get("role","")).lower() != str(role).lower():
            return False
        if step is not None and int(_derive_step(u)) != int(step):
            return False
        if requiresNextAttendance is not None and bool(u.get("requiresNextAttendance", False)) != bool(requiresNextAttendance):
            return False
        if faceRegistered is not None and bool(u.get("faceRegistered", False)) != bool(faceRegistered):
            return False
        return True

    if any(k in params for k in ("role","step2","requires")):
        users = [u for u in users if _ok(u)]
    return users

def set_allow_reregister(user_id: str, allow: bool) -> Dict[str, Any]:
    """
    UI 'Allow re-register' == backend registration lock inverted.
    allow=True  -> locked=False
    allow=False -> locked=True
    """
    return _json(requests.patch(
        f"{BASE_URL}/admin/users/{user_id}/registration-lock",
        json={"locked": (not bool(allow))},
        timeout=10
    ))

def set_requires(user_id: str, requires: bool) -> Dict[str, Any]:
    return _json(requests.patch(
        f"{BASE_URL}/admin/users/{user_id}/requires",
        json={"requires": bool(requires)},
        timeout=10
    ))

def set_registration_lock(user_id: str, locked: bool) -> Dict[str, Any]:
    return _json(requests.patch(
        f"{BASE_URL}/admin/users/{user_id}/registration-lock",
        json={"locked": bool(locked)},
        timeout=10
    ))

def get_user_flags(user_id: str) -> Dict[str, Any]:
    """
    Fetch latest flags (registrationLocked, faceRegistered, requiresNextAttendance)
    by scanning /admin/users. Safe when no dedicated /admin/user/<id>/flags exists.
    """
    try:
        data = _json(requests.get(f"{BASE_URL}/admin/users", timeout=10))
        arr = data.get("users") if isinstance(data, dict) else data
        if isinstance(arr, list):
            for u in arr:
                if str(u.get("userId", "")) == str(user_id):
                    return {
                        "registrationLocked": bool(u.get("registrationLocked", False)),
                        "faceRegistered": bool(u.get("faceRegistered", False)),
                        "requiresNextAttendance": bool(u.get("requiresNextAttendance", False)),
                    }
    except Exception:
        pass
    return {}

# ----------------- Teacher / Sessions -----------------
def get_teacher_subjects(teacher_user_id: str):
    data = _json(requests.get(
        f"{BASE_URL}/teacher/{teacher_user_id}/subjects",
        timeout=10
    ))
    if isinstance(data, dict) and isinstance(data.get("subjects"), list):
        return data["subjects"]
    return data if isinstance(data, list) else []

def start_session(teacher_user_id: str, subject_id: str):
    return _json(requests.post(
        f"{BASE_URL}/sessions/start",
        json={"teacherUserId": teacher_user_id, "subjectId": subject_id},
        timeout=40
    ))

def get_attendees(session_id: str):
    return _json(requests.get(
        f"{BASE_URL}/sessions/{session_id}/attendees",
        timeout=10
    ))



# ... keep everything you already have above ...

def export_csv(session_id: str) -> bytes:
    """
    Download CSV (bytes) for a session. UI writes it to disk.
    """
    r = requests.get(f"{BASE_URL}/sessions/{session_id}/export", timeout=20)
    r.raise_for_status()
    return r.content

def end_session(session_id: str):
    """
    Prefer /sessions/{id}/end; fall back to /sessions/end with JSON body.
    """
    try:
        return _json(requests.post(
            f"{BASE_URL}/sessions/{session_id}/end",
            timeout=10
        ))
    except Exception:
        return _json(requests.post(
            f"{BASE_URL}/sessions/end",
            json={"sessionId": session_id},
            timeout=10
        ))

def get_session(session_id: str):
    return _json(requests.get(
        f"{BASE_URL}/sessions/{session_id}",
        timeout=10
    ))

def apply_wifi(session_id: str):
    return _json(requests.post(
        f"{BASE_URL}/sessions/{session_id}/apply-wifi",
        json={},
        timeout=20
    ))