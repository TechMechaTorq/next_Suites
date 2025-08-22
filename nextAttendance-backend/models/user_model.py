# models/user_model.py
from config.db import get_collection

def users():
    return get_collection("users")
