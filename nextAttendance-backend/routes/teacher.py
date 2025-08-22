from fastapi import APIRouter, HTTPException
from models.user_model import users
from models.subject_model import subjects

router = APIRouter()

@router.get("/teacher/{userId}/subjects")
def teacher_subjects(userId: str):
    t = users().find_one({"userId": userId})
    if not t:
        raise HTTPException(404, "Teacher not found")
    cur = subjects().find({"teacherIds": {"$in": [userId]}})
    out = []
    for s in cur:
        out.append({
            "_id": s.get("_id"),
            "subjectName": s.get("subjectName"),
            "department": s.get("department"),
            "course": s.get("course"),
            "year": s.get("year"),
            "semester": s.get("semester"),
        })
    return {"subjects": out}
