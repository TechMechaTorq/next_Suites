
# nextAttendanceSuite (from scratch)

This repo includes:
- `nextAttendance-backend/` — FastAPI service for admin/teacher/session flows.
- `nextAttendance-ui/` — PyQt app (Pi/PC) for Admin + Teacher dashboards (keeps your face enrollment flow slot).
- `tools/seed.py` — Python seeder to populate MongoDB with Admin, Teachers, Students, and Subjects.

## Requirements (Windows 11)

- Python 3.10+
- MongoDB Atlas URI (SRV)
- (Optional) OpenWRT router for SSID control; start with DRY_RUN=1

## Quick Start

1) Backend
```powershell
cd nextAttendance-backend
copy .env.example .env
# Edit .env (MONGO_URI, DB_NAME, DRY_RUN=1 to start)
pip install -r requirements.txt
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

2) Seed sample data
```powershell
cd tools
pip install -r requirements.txt
python seed.py
```

3) UI
```powershell
cd ../nextAttendance-ui
$env:NA_API="http://127.0.0.1:8000"
pip install -r requirements.txt
python main.py
```

## Notes

- **Teacher login is OR-mode**: Password OR Face ID. If teacher hasn't completed face registration (Step-2), password login opens the Registration screen, not the dashboard.
- **Admin** sees Step-1 users, face status, and a **Registration Lock** toggle.
- **Start Session** generates an OPEN SSID (via `services/router/set_wifi.py`) and a 4-digit **Session PIN** (displayed on UI). Auto-ends at 5 minutes.
- **Discovery endpoint** is included for Android (Phase 2): `/.well-known/nextattendance`.

Edit `services/router/set_wifi.py` to match your actual OpenWRT CLI usage; start with `DRY_RUN=1` in `.env` while testing.
