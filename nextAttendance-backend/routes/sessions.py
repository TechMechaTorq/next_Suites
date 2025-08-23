# routes/sessions.py
from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel
from datetime import datetime, timedelta
from bson import ObjectId
import random, re, logging, csv, io

from config.db import db

router = APIRouter(prefix="/sessions", tags=["sessions"])
log = logging.getLogger("sessions")
if not log.handlers:
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter("[sessions] %(levelname)s: %(message)s"))
    log.addHandler(h)
log.setLevel(logging.INFO)
log.info("loaded routes/sessions.py")

users_col = db["users"]
subs_col  = db["subjects"]
sess_col  = db["sessions"]
att_col   = db["attendances"]

# TTL index
try:
    sess_col.create_index("expiresAt", expireAfterSeconds=0)
except Exception as e:
    log.warning(f"TTL index create failed: {e}")

class StartSessionIn(BaseModel):
    teacherUserId: str
    subjectId: str

class EndSessionIn(BaseModel):
    sessionId: str

class ExtendIn(BaseModel):
    sessionId: str
    minutes: int = 5

def _sanitize(name: str) -> str:
    """Uppercase, keep [A-Z0-9_], collapse underscores, trim edges."""
    name = (name or "").strip().upper().replace(" ", "_")
    name = re.sub(r"[^A-Z0-9_]+", "", name)      # drop non-allowed
    name = re.sub(r"_+", "_", name).strip("_")   # collapse underscores
    return name

def _make_ssid(dept: str, teacher_user_id: str, subject_name: str) -> str:
    base = f"{dept}_{teacher_user_id}_{subject_name}"
    ssid = _sanitize(base)[:31]  # cap for safety
    return ssid or "SESSION"

def _pin4() -> str:
    return f"{random.randint(0, 9999):04d}"

def _apply_router(ssid: str, pin: str):
    """Try to configure router; return dict with ok/bool + message."""
    try:
        from services.router.set_wifi import apply_ephemeral_ssid
        res = apply_ephemeral_ssid(ssid, pin)
        ok = bool(res.get("ok", False))
        msg = str(res.get("msg") or res.get("message") or res.get("error") or "")
        return {"ok": ok, "msg": msg}
    except Exception as ex:
        return {"ok": False, "msg": f"{ex}"}

@router.post("/start")
def start_session(payload: StartSessionIn):
    log.info(f"start_session: teacherUserId={payload.teacherUserId} subjectId={payload.subjectId}")
    t_uid = payload.teacherUserId.strip()
    sub_id = payload.subjectId.strip()

    teacher = users_col.find_one({"userId": t_uid})
    if not teacher:
        raise HTTPException(404, "Teacher not found")
    if str(teacher.get("role","")).lower() != "teacher":
        raise HTTPException(400, "User is not a teacher")

    subj = subs_col.find_one({"_id": sub_id})
    if not subj:
        raise HTTPException(404, "Subject not found for this teacher")

    dept = subj.get("department") or teacher.get("department") or ""
    subject_name = subj.get("subjectName") or ""

    ssid = _make_ssid(dept, t_uid, subject_name)
    pin  = _pin4()

    now  = datetime.utcnow()
    ends = now + timedelta(minutes=5)

    # create session doc first (router may be slow)
    doc = {
        "_id": str(ObjectId()),
        "sessionId": None,
        "teacherUserId": t_uid,
        "subjectId": sub_id,
        "dept": dept,
        "subjectName": subject_name,
        "ssid": ssid,
        "pin": pin,
        "status": "active",
        "startedAt": now,
        "expiresAt": ends,
        "routerApplied": False,
        "routerMsg": "",
    }
    doc["sessionId"] = doc["_id"]
    sess_col.insert_one(doc)

    # Try router apply once (short)
    r = _apply_router(ssid, pin)
    sess_col.update_one(
        {"sessionId": doc["sessionId"]},
        {"$set": {"routerApplied": bool(r["ok"]), "routerMsg": r["msg"], "routerAt": datetime.utcnow()}}
    )
    log.info(f"router apply: ok={r['ok']} msg={r['msg']!r}")

    # fresh copy for return
    fresh = sess_col.find_one({"sessionId": doc["sessionId"]}, {"_id": 0})
    return {**fresh, "endsAt": ends.isoformat() + "Z"}

@router.get("/{session_id}")
def get_session(session_id: str):
    s = sess_col.find_one({"sessionId": session_id}, {"_id": 0})
    if not s:
        raise HTTPException(404, "Session not found")
    return s

@router.post("/{session_id}/apply-wifi")
def reapply_wifi(session_id: str):
    s = sess_col.find_one({"sessionId": session_id})
    if not s:
        raise HTTPException(404, "Session not found")
    if s.get("status") == "ended":
        raise HTTPException(400, "Session already ended")
    r = _apply_router(s.get("ssid",""), s.get("pin",""))
    sess_col.update_one(
        {"sessionId": session_id},
        {"$set": {"routerApplied": bool(r["ok"]), "routerMsg": r["msg"], "routerAt": datetime.utcnow()}}
    )
    return {"ok": bool(r["ok"]), "msg": r["msg"]}

@router.post("/extend")
def extend_session(body: ExtendIn):
    sid = (body.sessionId or "").strip()
    log.info(f"extend_session: sessionId={sid} minutes={body.minutes}")
    if not sid:
        raise HTTPException(400, "Missing sessionId")
    s = sess_col.find_one({"sessionId": sid})
    if not s:
        raise HTTPException(404, "Session not found")
    if s.get("status") == "ended":
        raise HTTPException(400, "Session already ended")

    minutes = max(1, int(body.minutes or 5))
    new_exp = datetime.utcnow() + timedelta(minutes=minutes)
    sess_col.update_one({"sessionId": sid}, {"$set": {"expiresAt": new_exp}})

    # optional: re-apply on extend
    r = _apply_router(s.get("ssid",""), s.get("pin",""))
    if not r["ok"]:
        log.warning(f"router re-apply failed on extend: {r['msg']}")

    return {"ok": True, "endsAt": new_exp.isoformat() + "Z"}

@router.post("/end")
def end_session(body: EndSessionIn):
    sid = (body.sessionId or "").strip()
    log.info(f"end_session: sessionId={sid}")
    if not sid:
        raise HTTPException(400, "Missing sessionId")
    s = sess_col.find_one({"sessionId": sid})
    if not s:
        raise HTTPException(404, "Session not found")

    sess_col.update_one(
        {"sessionId": sid},
        {"$set": {"status": "ended", "expiresAt": datetime.utcnow()}}
    )
    try:
        from services.router.set_wifi import discard_ephemeral_ssid
        discard_ephemeral_ssid()
        log.info("router discard: ok")
    except Exception as ex:
        log.exception(f"router discard failed: {ex}")
    return {"ok": True}

@router.post("/{session_id}/end")
def end_session_by_path(session_id: str):
    body = EndSessionIn(sessionId=session_id)
    return end_session(body)

@router.get("/{session_id}/attendees")
def get_attendees(session_id: str):
    rows = list(att_col.find({"sessionId": session_id}, {"_id": 0}))
    log.info(f"attendees: sessionId={session_id} count={len(rows)}")
    return {"attendees": rows}

@router.get("/{session_id}/export")
def export_csv(session_id: str):
    rows = list(att_col.find({"sessionId": session_id}, {"_id": 0}))
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["rollNo", "name", "faceDetected", "timestamp"])
    for a in rows:
        ts = a.get("at") or a.get("seenAt") or a.get("timestamp") or ""
        w.writerow([a.get("rollNo",""), a.get("name",""), "yes" if a.get("faceDetected") else "no", ts])
    data = buf.getvalue().encode("utf-8")
    log.info(f"export: sessionId={session_id} bytes={len(data)}")
    return Response(
        content=data,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="attendance_{session_id}.csv"'}
    )
