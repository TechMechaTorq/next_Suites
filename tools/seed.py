from pymongo import MongoClient
from passlib.hash import bcrypt
import os

MONGO_URI = os.getenv("MONGO_URI", "mongodb+srv://user1234:Visu1234@cluster0.au90aau.mongodb.net/?retryWrites=true&w=majority")
DB_NAME = os.getenv("DB_NAME", "NEXTATTENDANCE-DB")

client = MongoClient(MONGO_URI)
db = client[DB_NAME]

def upsert_user(userId, name, role, dept, password, requiresNextAttendance, faceRegistered=False, registrationLocked=False):
    db.users.update_one({"userId": userId}, {"$set": {
        "userId": userId,
        "name": name,
        "role": role,
        "department": dept,
        "passwordHash": bcrypt.hash(password),
        "requiresNextAttendance": requiresNextAttendance,
        "faceRegistered": faceRegistered,
        "registrationLocked": registrationLocked,
    }}, upsert=True)

def add_subject(_id, department, course, year, semester, subjectName, teacherUserId):
    db.subjects.update_one({"_id": _id}, {"$set": {
        "_id": _id,
        "department": department,
        "course": course,
        "year": year,
        "semester": semester,
        "subjectName": subjectName,
        "teacherIds": [teacherUserId]
    }}, upsert=True)

def main():
    print("Seeding", DB_NAME)
    upsert_user("admin001", "System Admin", "admin", "CSE", "admin1234", True, faceRegistered=True, registrationLocked=True)
    upsert_user("TCH_CSE_001", "Anita Rao", "teacher", "CSE", "pass1234", True, faceRegistered=True, registrationLocked=True)
    upsert_user("TCH_CSE_002", "Vikram Singh", "teacher", "CSE", "pass1234", True, faceRegistered=False, registrationLocked=False)

    # Students CSE001..CSE030
    # First 10 require nextAttendance (Step-2 needed), others don't.
    for i in range(1, 31):
        roll = f"CSE{i:03d}"
        requires = True if i <= 10 else False
        face_reg = (i % 4 == 0)
        upsert_user(roll, f"Student {i}", "student", "CSE", "stud1234",
                    requiresNextAttendance=requires,
                    faceRegistered=face_reg,
                    registrationLocked=face_reg)
        db.users.update_one({"userId": roll}, {"$set": {"rollNo": roll, "batch": "2023-2027"}})

    add_subject("SUBJ_DS", "CSE", "BTECH_CSE", 2, 3, "DATA_STRUCTURES", "TCH_CSE_001")
    add_subject("SUBJ_FLAT", "CSE", "BTECH_CSE", 2, 3, "FLAT", "TCH_CSE_001")
    add_subject("SUBJ_OS", "CSE", "BTECH_CSE", 3, 5, "OPERATING_SYSTEMS", "TCH_CSE_002")
    print("Done.")

if __name__ == "__main__":
    main()
