import os
import json
import time
from datetime import datetime, timedelta, timezone
from functools import wraps
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

import jwt
from bson import ObjectId
from dotenv import load_dotenv
from flask import Flask, jsonify, request
from flask_cors import CORS
from pymongo import MongoClient
from werkzeug.security import generate_password_hash, check_password_hash

load_dotenv()

app = Flask(__name__)
CORS(app)

MONGO_URI = os.getenv("MONGO_URI")
if not MONGO_URI:
    env_file = Path(__file__).with_name(".env")
    if env_file.is_file():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            candidate = line.strip()
            if candidate.startswith(("mongodb://", "mongodb+srv://")):
                MONGO_URI = candidate
                break
MONGO_URI = MONGO_URI or "mongodb://localhost:27017"
DB_NAME = os.getenv("DB_NAME", "workbridge")
JWT_SECRET = os.getenv("JWT_SECRET", "dev-secret-change-me")
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")

client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
db = client[DB_NAME]
users = db.users
jobs = db.jobs
applications = db.applications
messages = db.messages
notifications = db.notifications

def clean(doc):
    if not doc:
        return None
    doc["_id"] = str(doc["_id"])
    return doc

def token_for(user):
    payload = {
        "sub": str(user["_id"]),
        "email": user["email"],
        "role": user["role"],
        "exp": datetime.now(timezone.utc) + timedelta(days=2),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")

def current_user():
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return None
    try:
        payload = jwt.decode(header.split(" ", 1)[1], JWT_SECRET, algorithms=["HS256"])
        return users.find_one({"_id": ObjectId(payload["sub"])})
    except Exception:
        return None

def auth_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user:
            return jsonify({"error": "Authentication required"}), 401
        return fn(user, *args, **kwargs)
    return wrapper

def user_public(user):
    return {
        "id": str(user["_id"]),
        "name": user.get("name", ""),
        "email": user.get("email", ""),
        "phone": user.get("phone", ""),
        "role": user.get("role", "worker"),
        "location": user.get("location", ""),
        "bio": user.get("bio", ""),
        "skills": user.get("skills", []),
        "availability": user.get("availability", "Flexible"),
        "experience": user.get("experience", []),
        "completedTasks": user.get("completedTasks", 0),
        "verifiedSkills": user.get("verifiedSkills", []),
    }

def normalize_job(job):
    j = clean(job)
    if j.get("employerId"):
        j["employerId"] = str(j["employerId"])
    return j

def create_notification(user_id, notification_type, message, job_id):
    notifications.insert_one({
        "userId": user_id,
        "type": notification_type,
        "message": message,
        "jobId": job_id,
        "read": False,
        "createdAt": datetime.now(timezone.utc),
    })

def normalize_notification(notification):
    item = clean(notification)
    item["userId"] = str(item["userId"])
    item["jobId"] = str(item["jobId"])
    return item

@app.get("/api/health")
def health():
    return jsonify({"status": "ok", "service": "WorkBridge API"})

@app.post("/api/auth/register")
def register():
    data = request.get_json() or {}
    required = ["name", "email", "password", "role"]
    if any(not data.get(k) for k in required):
        return jsonify({"error": "Name, email, password and role are required"}), 400

    role = data["role"].lower()
    if role not in ["worker", "business"]:
        return jsonify({"error": "Role must be worker or business"}), 400

    email = data["email"].strip().lower()
    if users.find_one({"email": email}):
        return jsonify({"error": "Email already registered"}), 409

    user = {
        "name": data["name"].strip(),
        "email": email,
        "password": generate_password_hash(data["password"]),
        "role": role,
        "phone": str(data.get("phone", "")).strip(),
        "location": data.get("location", ""),
        "bio": data.get("bio", ""),
        "skills": data.get("skills", []),
        "availability": data.get("availability", "Flexible"),
        "experience": [],
        "completedTasks": 0,
        "verifiedSkills": [],
        "createdAt": datetime.now(timezone.utc),
    }
    result = users.insert_one(user)
    user["_id"] = result.inserted_id
    return jsonify({"token": token_for(user), "user": user_public(user)}), 201

@app.post("/api/auth/login")
def login():
    data = request.get_json() or {}
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")
    user = users.find_one({"email": email})

    if not user or not check_password_hash(user["password"], password):
        return jsonify({"error": "Invalid email or password"}), 401

    return jsonify({"token": token_for(user), "user": user_public(user)})

@app.post("/api/auth/google")
def google_login():
    if not GOOGLE_CLIENT_ID:
        return jsonify({"error": "Google sign-in is not configured. Use email and password for now."}), 503

    credential = (request.get_json() or {}).get("credential", "").strip()
    if not credential:
        return jsonify({"error": "Google credential is required"}), 400

    try:
        query = urlencode({"id_token": credential})
        with urlopen(f"https://oauth2.googleapis.com/tokeninfo?{query}", timeout=10) as response:
            claims = json.load(response)
    except Exception:
        return jsonify({"error": "Google sign-in could not verify this account"}), 401

    if (
        claims.get("aud") != GOOGLE_CLIENT_ID
        or claims.get("iss") not in ("accounts.google.com", "https://accounts.google.com")
        or int(claims.get("exp", 0)) <= int(time.time())
        or claims.get("email_verified") not in (True, "true")
        or not claims.get("email")
        or not claims.get("sub")
    ):
        return jsonify({"error": "Google account verification failed"}), 401

    email = claims["email"].strip().lower()
    user = users.find_one({"googleId": claims["sub"]}) or users.find_one({"email": email})
    if user:
        if user.get("googleId") != claims["sub"]:
            users.update_one({"_id": user["_id"]}, {"$set": {"googleId": claims["sub"]}})
            user["googleId"] = claims["sub"]
    else:
        user = {
            "name": claims.get("name") or email.split("@", 1)[0],
            "email": email,
            "googleId": claims["sub"],
            "password": generate_password_hash(os.urandom(32).hex()),
            "role": "worker",
            "location": "",
            "bio": "",
            "skills": [],
            "availability": "Flexible",
            "experience": [],
            "completedTasks": 0,
            "verifiedSkills": [],
            "createdAt": datetime.now(timezone.utc),
        }
        result = users.insert_one(user)
        user["_id"] = result.inserted_id

    return jsonify({"token": token_for(user), "user": user_public(user)})

@app.get("/api/me")
@auth_required
def me(user):
    return jsonify({"user": user_public(user)})

@app.put("/api/me")
@auth_required
def update_me(user):
    data = request.get_json() or {}
    allowed = ["name", "phone", "location", "bio", "skills", "availability"]
    update = {k: data[k] for k in allowed if k in data}
    if "phone" in update:
        update["phone"] = str(update["phone"]).strip()
    if "skills" in update and isinstance(update["skills"], str):
        update["skills"] = [x.strip() for x in update["skills"].split(",") if x.strip()]
    users.update_one({"_id": user["_id"]}, {"$set": update})
    updated = users.find_one({"_id": user["_id"]})
    return jsonify({"user": user_public(updated)})

@app.get("/api/jobs")
def list_jobs():
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    location = request.args.get("location", "").strip()

    query = {}
    if q:
        query["$or"] = [
            {"title": {"$regex": q, "$options": "i"}},
            {"description": {"$regex": q, "$options": "i"}},
            {"skills": {"$regex": q, "$options": "i"}},
        ]
    if category:
        query["category"] = {"$regex": category, "$options": "i"}
    if location:
        query["location"] = {"$regex": location, "$options": "i"}

    result = jobs.find(query).sort("createdAt", -1)
    return jsonify({"jobs": [normalize_job(x) for x in result]})

@app.get("/api/jobs/<job_id>")
def get_job(job_id):
    try:
        job = jobs.find_one({"_id": ObjectId(job_id)})
    except Exception:
        return jsonify({"error": "Invalid job id"}), 400
    if not job:
        return jsonify({"error": "Job not found"}), 404

    employer = users.find_one({"_id": job["employerId"]})
    data = normalize_job(job)
    data["employer"] = {
        "name": employer.get("name", "Business") if employer else "Business",
        "location": employer.get("location", "") if employer else "",
    }
    return jsonify({"job": data})

@app.get("/api/jobs/<job_id>/applicants")
@auth_required
def job_applicants(user, job_id):
    try:
        oid = ObjectId(job_id)
    except Exception:
        return jsonify({"error": "Invalid job id"}), 400

    job = jobs.find_one({"_id": oid})
    if not job:
        return jsonify({"error": "Job not found"}), 404
    if job["employerId"] != user["_id"]:
        return jsonify({"error": "Only the task owner can view applicants"}), 403

    output = []
    for application in applications.find({"jobId": oid}).sort("createdAt", -1):
        candidate = users.find_one({"_id": application["workerId"]})
        if candidate:
            output.append({
                "id": str(candidate["_id"]),
                "name": candidate.get("name", "Applicant"),
                "email": candidate.get("email", ""),
                "phone": candidate.get("phone", ""),
                "location": candidate.get("location", ""),
                "skills": candidate.get("skills", []),
                "status": application.get("status", "applied"),
                "appliedAt": application.get("createdAt"),
            })
    return jsonify({"applicants": output})

@app.delete("/api/jobs/<job_id>")
@auth_required
def delete_job(user, job_id):
    try:
        oid = ObjectId(job_id)
    except Exception:
        return jsonify({"error": "Invalid job id"}), 400

    job = jobs.find_one({"_id": oid})
    if not job:
        return jsonify({"error": "Job not found"}), 404
    if job["employerId"] != user["_id"]:
        return jsonify({"error": "Only the task owner can delete this task"}), 403

    jobs.delete_one({"_id": oid, "employerId": user["_id"]})
    applications.delete_many({"jobId": oid})
    notifications.delete_many({"jobId": oid})
    return jsonify({"message": "Task deleted"})

@app.post("/api/jobs")
@auth_required
def create_job(user):
    data = request.get_json() or {}
    required = ["title", "description", "skills", "budgetMin", "budgetMax", "duration", "location", "category"]
    if any(k not in data or data[k] in ["", None] for k in required):
        return jsonify({"error": "Please fill all task fields"}), 400

    skills = data["skills"]
    if isinstance(skills, str):
        skills = [x.strip() for x in skills.split(",") if x.strip()]

    job = {
        "title": data["title"].strip(),
        "description": data["description"].strip(),
        "skills": skills,
        "budgetMin": float(data["budgetMin"]),
        "budgetMax": float(data["budgetMax"]),
        "duration": data["duration"],
        "location": data["location"],
        "category": data["category"],
        "status": "open",
        "employerId": user["_id"],
        "createdAt": datetime.now(timezone.utc),
        "applicants": 0,
    }
    result = jobs.insert_one(job)
    job["_id"] = result.inserted_id
    worker_ids = [worker["_id"] for worker in users.find(
        {"role": "worker", "_id": {"$ne": user["_id"]}},
        {"_id": 1},
    )]
    if worker_ids:
        now = datetime.now(timezone.utc)
        notifications.insert_many([{
            "userId": worker_id,
            "type": "new_job",
            "message": f"A new task was posted: {job['title']}",
            "jobId": result.inserted_id,
            "read": False,
            "createdAt": now,
        } for worker_id in worker_ids])
    return jsonify({"job": normalize_job(job)}), 201

@app.get("/api/jobs/<job_id>/match")
@auth_required
def match_job(user, job_id):
    try:
        job = jobs.find_one({"_id": ObjectId(job_id)})
    except Exception:
        return jsonify({"error": "Invalid job id"}), 400
    if not job:
        return jsonify({"error": "Job not found"}), 404

    worker_skills = {str(s).lower() for s in user.get("skills", [])}
    job_skills = {str(s).lower() for s in job.get("skills", [])}
    overlap = worker_skills.intersection(job_skills)
    skill_score = (len(overlap) / max(len(job_skills), 1)) * 70

    location_score = 15 if (
        not job.get("location") or
        not user.get("location") or
        job["location"].lower() in user["location"].lower() or
        user["location"].lower() in job["location"].lower()
    ) else 0

    availability_score = 15 if user.get("availability") in ["Flexible", job.get("duration")] else 8
    score = round(min(100, skill_score + location_score + availability_score))

    return jsonify({
        "score": score,
        "matchedSkills": sorted(overlap),
        "explanation": "Score combines skill overlap, location compatibility and availability."
    })

@app.get("/api/jobs/<job_id>/fair-pay")
def fair_pay(job_id):
    try:
        job = jobs.find_one({"_id": ObjectId(job_id)})
    except Exception:
        return jsonify({"error": "Invalid job id"}), 400
    if not job:
        return jsonify({"error": "Job not found"}), 404

    low = float(job["budgetMin"])
    high = float(job["budgetMax"])
    midpoint = round((low + high) / 2)
    return jsonify({
        "recommendedMin": round(low),
        "recommendedMax": round(high),
        "midpoint": midpoint,
        "basis": "Illustrative estimate based on the task budget, required skills and duration supplied by the business."
    })

@app.post("/api/jobs/<job_id>/apply")
@auth_required
def apply_job(user, job_id):
    try:
        oid = ObjectId(job_id)
    except Exception:
        return jsonify({"error": "Invalid job id"}), 400

    job = jobs.find_one({"_id": oid})
    if not job:
        return jsonify({"error": "Job not found"}), 404
    if job.get("employerId") == user["_id"]:
        return jsonify({"error": "You cannot apply to your own task"}), 403

    if applications.find_one({"jobId": oid, "workerId": user["_id"]}):
        return jsonify({"error": "You already applied"}), 409

    app_doc = {
        "jobId": oid,
        "workerId": user["_id"],
        "status": "applied",
        "createdAt": datetime.now(timezone.utc),
    }
    applications.insert_one(app_doc)
    jobs.update_one({"_id": oid}, {"$inc": {"applicants": 1}})
    create_notification(
        job["employerId"],
        "application",
        f"A user applied for: {job['title']}",
        oid,
    )
    return jsonify({"message": "Application submitted"})

@app.get("/api/my/applications")
@auth_required
def my_applications(user):
    docs = applications.find({"workerId": user["_id"]}).sort("createdAt", -1)
    output = []
    for a in docs:
        job = jobs.find_one({"_id": a["jobId"]})
        if job:
            item = normalize_job(job)
            item["applicationStatus"] = a["status"]
            output.append(item)
    return jsonify({"applications": output})

@app.get("/api/my/jobs")
@auth_required
def my_jobs(user):
    docs = jobs.find({"employerId": user["_id"]}).sort("createdAt", -1)
    output = []
    for job in docs:
        item = normalize_job(job)
        item["applicants"] = applications.count_documents({"jobId": job["_id"]})
        output.append(item)
    return jsonify({"jobs": output})

@app.get("/api/notifications")
@auth_required
def get_notifications(user):
    docs = notifications.find({"userId": user["_id"]}).sort("createdAt", -1).limit(50)
    return jsonify({"notifications": [normalize_notification(item) for item in docs]})

@app.patch("/api/notifications/<notification_id>/read")
@auth_required
def mark_notification_read(user, notification_id):
    try:
        oid = ObjectId(notification_id)
    except Exception:
        return jsonify({"error": "Invalid notification id"}), 400
    result = notifications.update_one(
        {"_id": oid, "userId": user["_id"]},
        {"$set": {"read": True}},
    )
    if not result.matched_count:
        return jsonify({"error": "Notification not found"}), 404
    return jsonify({"message": "Notification marked as read"})

@app.get("/api/messages")
@auth_required
def get_messages(user):
    docs = messages.find({
        "$or": [{"senderId": user["_id"]}, {"receiverId": user["_id"]}]
    }).sort("createdAt", -1).limit(100)

    output = []
    for m in docs:
        item = clean(m)
        item["senderId"] = str(item["senderId"])
        item["receiverId"] = str(item["receiverId"])
        output.append(item)
    return jsonify({"messages": output})

@app.post("/api/messages")
@auth_required
def send_message(user):
    data = request.get_json() or {}
    if not data.get("receiverId") or not data.get("text"):
        return jsonify({"error": "Receiver and message are required"}), 400
    receiver_ref = str(data["receiverId"]).strip()
    try:
        receiver = users.find_one({"_id": ObjectId(receiver_ref)})
    except Exception:
        receiver = None

    if not receiver:
        receiver = users.find_one({"email": receiver_ref.lower()})
    if not receiver:
        return jsonify({"error": "Recipient not found. Use a registered email or user ID."}), 404

    msg = {
        "senderId": user["_id"],
        "receiverId": receiver["_id"],
        "text": data["text"].strip(),
        "createdAt": datetime.now(timezone.utc),
    }
    messages.insert_one(msg)
    return jsonify({"message": "Message sent"}), 201

@app.post("/api/seed")
def seed():
    if users.count_documents({}) > 0 or jobs.count_documents({}) > 0:
        return jsonify({"message": "Database already has data"})

    business = {
        "name": "GreenTech Solutions",
        "email": "business@example.com",
        "password": generate_password_hash("password123"),
        "role": "business",
        "location": "Hyderabad, India",
        "bio": "Small business looking for flexible digital talent.",
        "skills": [],
        "availability": "Flexible",
        "experience": [],
        "completedTasks": 0,
        "verifiedSkills": [],
    }
    worker = {
        "name": "Demo Worker",
        "email": "worker@example.com",
        "password": generate_password_hash("password123"),
        "role": "worker",
        "location": "India",
        "bio": "Student and junior developer interested in short-term projects.",
        "skills": ["Python", "React", "HTML", "CSS", "Data Entry"],
        "availability": "Flexible",
        "experience": [],
        "completedTasks": 5,
        "verifiedSkills": ["Python", "HTML"],
    }
    b_id = users.insert_one(business).inserted_id
    w_id = users.insert_one(worker).inserted_id

    demo_jobs = [
        {
            "title": "Website UI Design",
            "description": "Design a clean responsive landing page for a small business.",
            "skills": ["Figma", "UI Design", "HTML"],
            "budgetMin": 2000, "budgetMax": 4000,
            "duration": "2 Days", "location": "Remote / India", "category": "Design",
            "status": "open", "employerId": b_id, "applicants": 3,
            "createdAt": datetime.now(timezone.utc)
        },
        {
            "title": "Data Entry Work",
            "description": "Enter product details into an existing spreadsheet and verify records.",
            "skills": ["Excel", "Data Entry"],
            "budgetMin": 800, "budgetMax": 1500,
            "duration": "3 Days", "location": "Remote / India", "category": "Admin",
            "status": "open", "employerId": b_id, "applicants": 6,
            "createdAt": datetime.now(timezone.utc)
        },
        {
            "title": "Social Media Content",
            "description": "Create short promotional posts for a new product campaign.",
            "skills": ["Content Writing", "Social Media"],
            "budgetMin": 1500, "budgetMax": 3000,
            "duration": "5 Days", "location": "Remote / India", "category": "Marketing",
            "status": "open", "employerId": b_id, "applicants": 4,
            "createdAt": datetime.now(timezone.utc)
        },
    ]
    jobs.insert_many(demo_jobs)
    return jsonify({
        "message": "Demo data created",
        "worker": {"email": "worker@example.com", "password": "password123"},
        "business": {"email": "business@example.com", "password": "password123"}
    })

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "5000")))

if __name__ == "__main__":
    from waitress import serve

    serve(app, host="0.0.0.0", port=int(os.getenv("PORT", "5000")))
