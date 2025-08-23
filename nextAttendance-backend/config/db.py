# config/db.py
import os
import sys
import logging
from pymongo import MongoClient

log = logging.getLogger("db")
if not log.handlers:
    h = logging.StreamHandler(sys.stdout)
    h.setFormatter(logging.Formatter("[db] %(message)s"))
    log.addHandler(h)
log.setLevel(logging.INFO)

# ---------- config ----------
DB_NAME   = os.getenv("MONGO_DB_NAME", "NEXTATTENDANCE-DB")
LOCAL_URI = os.getenv("MONGO_LOCAL_URI", "mongodb://127.0.0.1:27017")
ATLAS_URI = os.getenv("MONGO_ATLAS_URI", "mongodb+srv://user1234:Visu1234@cluster0.au90aau.mongodb.net/?retryWrites=true&w=majority&appName=Cluster0")  # e.g. mongodb+srv://user:pass@cluster0.xxx.mongodb.net/?retryWrites=true&w=majority

# Clients are cached after first use
_local_cli = None
_atlas_cli = None


# ---------- internal client makers ----------
def _local_client():
    """Create/cache a local MongoClient (no TLS)."""
    global _local_cli
    if _local_cli is None:
        _local_cli = MongoClient(
            LOCAL_URI,
            serverSelectionTimeoutMS=1500,
            connectTimeoutMS=1500,
            socketTimeoutMS=2000,
            uuidRepresentation="standard",
        )
        try:
            _local_cli.admin.command("ping")
            log.info(f"local ok: {LOCAL_URI}")
        except Exception as e:
            log.warning(f"local ping failed ({LOCAL_URI}): {e}")
    return _local_cli


def _atlas_client_or_none():
    """Create/cache an Atlas MongoClient if reachable; return None if not."""
    global _atlas_cli
    if not ATLAS_URI:
        return None

    if _atlas_cli is None:
        try:
            _atlas_cli = MongoClient(
                ATLAS_URI,
                serverSelectionTimeoutMS=2000,
                connectTimeoutMS=2000,
                socketTimeoutMS=3000,
                uuidRepresentation="standard",
            )
            _atlas_cli.admin.command("ping")  # may raise when offline
            log.info("atlas ok")
        except Exception as e:
            log.warning(f"atlas not available: {e}")
            _atlas_cli = None
    else:
        # Re-validate cached client; drop if it went bad
        try:
            _atlas_cli.admin.command("ping")
        except Exception:
            _atlas_cli = None
    return _atlas_cli


# ---------- what the app should import ----------
# Local-first: the canonical 'db' handle is always local.
db = _local_client()[DB_NAME]


def get_database():
    """Return the primary database handle used by the app (local-first design)."""
    return db


# ---------- helpers used by sync/debug ----------
def get_local_db():
    """Explicit local DB handle."""
    return _local_client()[DB_NAME]


def get_atlas_db_or_none():
    """Return Atlas DB handle if reachable, else None (do NOT raise)."""
    cli = _atlas_client_or_none()
    return cli[DB_NAME] if cli is not None else None


def which_backend():
    """
    For debug endpoints: reports where Atlas is reachable right now.
    NOTE: app uses local as primary regardless; this only tells availability.
    """
    return "atlas" if get_atlas_db_or_none() is not None else "local"


# Back-compat alias some routes used earlier
def current_backend():
    return which_backend()


# ---------- convenience for models expecting get_collection()/users() ----------
def get_collection(name: str):
    """Return a live collection from the primary DB (local-first)."""
    return get_database()[name]


def users():
    return get_collection("users")


def subjects():
    return get_collection("subjects")


def sessions():
    return get_collection("sessions")


def attendances():
    return get_collection("attendances")