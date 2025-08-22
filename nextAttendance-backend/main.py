from fastapi import FastAPI

from routes.auth import router as auth_router
from routes.admin_users import router as admin_router
from routes.teacher import router as teacher_router
from routes.sessions import router as sessions_router
from routes.discovery import router as discovery_router
from routes.attendance import router as attendance_router
from routes.face import router as face_router
from routes.debug_db import router as debug_router  # <-- added
from routes.sync import router as sync_router
from services.sync.sync_service import start_sync_thread


app = FastAPI(title="nextAttendance Backend v1.1")

app.include_router(auth_router, tags=["auth"])
app.include_router(admin_router, tags=["admin"])
app.include_router(teacher_router, tags=["teacher"])
app.include_router(sessions_router, tags=["sessions"])
app.include_router(discovery_router, tags=["discovery"])
app.include_router(attendance_router, tags=["attendance"])
app.include_router(face_router, tags=["face"])
app.include_router(debug_router, tags=["debug"])  # <-- added
app.include_router(sync_router, tags=["sync"])

@app.on_event("startup")
def _start_sync():
    start_sync_thread()  
    
    
@app.get("/health")
def health():
    return {"ok": True}
