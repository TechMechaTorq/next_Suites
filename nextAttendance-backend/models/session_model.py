# models/session_model.py
from config.db import get_collection

def sessions():
    return get_collection("sessions")

def attendances():
    return get_collection("attendances")
