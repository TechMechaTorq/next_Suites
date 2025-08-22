from pymongo import MongoClient

MONGO_URI = "mongodb+srv://user1234:Visu1234@cluster0.au90aau.mongodb.net/?retryWrites=true&w=majority"
DB_NAME = "NEXTATTENDANCE-DB"

doc = MongoClient(MONGO_URI)[DB_NAME].users.find_one(
    {"userId": "TCH_CSE_001"},
    {"_id": 0, "userId": 1, "name": 1, "role": 1, "passwordHash": 1}
)
print(doc)
