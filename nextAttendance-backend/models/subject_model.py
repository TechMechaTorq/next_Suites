# models/subject_model.py
from config.db import get_collection

def subjects():
    return get_collection("subjects")
