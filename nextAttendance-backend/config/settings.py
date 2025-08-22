import os
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# load ../.env
load_dotenv(os.path.join(os.path.dirname(BASE_DIR), ".env"))

MONGO_URI = os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017")
DB_NAME = os.getenv("DB_NAME", "nextAttendanceDB")

ROUTER_PY = os.getenv("ROUTER_PY", "python")
SET_WIFI_PATH = os.getenv("SET_WIFI_PATH", "./services/router/set_wifi.py")
SSID_TTL_SECONDS = int(os.getenv("SSID_TTL_SECONDS", "300"))
DRY_RUN = os.getenv("DRY_RUN", "1") == "1"
