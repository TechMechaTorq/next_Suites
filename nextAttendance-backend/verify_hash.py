from pymongo import MongoClient
from passlib.hash import bcrypt

MONGO_URI = "mongodb+srv://user1234:Visu1234@cluster0.au90aau.mongodb.net/?retryWrites=true&w=majority"
DB_NAME = "NEXTATTENDANCE-DB"

u = MongoClient(MONGO_URI)[DB_NAME].users.find_one({"userId": "TCH_CSE_001"}, {"passwordHash": 1})
print("user found:", bool(u))
print("verify(pass1234):", bcrypt.verify("pass1234", u["passwordHash"]) if u else None)
