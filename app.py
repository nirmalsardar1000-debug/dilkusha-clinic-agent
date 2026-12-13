import os
import re
import uuid
import sqlite3
from datetime import datetime, date, time, timedelta
from zoneinfo import ZoneInfo

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

APP_NAME = "Dilkusha Clinic Appointment Assistant"
TZ = ZoneInfo("Asia/Kolkata")
DB_PATH = os.getenv("DATABASE_PATH", "clinic_appointments.db")
ADMIN_KEY = os.getenv("ADMIN_KEY", "change-this-admin-key")

app = FastAPI(title=APP_NAME, version="1.0.0")
app.mount("/static", StaticFiles(directory="static"), name="static")

# Simple in-process conversation memory. Confirmed appointments are stored in SQLite.
sessions = {}

DEPARTMENTS = {
    "general medicine": ["general medicine", "medicine", "general", "জেনারেল মেডিসিন", "মেডিসিন"],
    "ent": ["ent", "ear", "nose", "throat", "নাক", "কান", "গলা", "ইএনটি"],
    "child specialist": ["child", "children", "paediatric", "pediatric", "শিশু", "বাচ্চা", "চাইল্ড"],
}

class ChatRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=100)
    message: str = Field(min_length=1, max_length=1000)

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as conn:
        conn.execute("""
        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            serial_no INTEGER NOT NULL,
            patient_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            department TEXT NOT NULL,
            appointment_date TEXT NOT NULL,
            appointment_time TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(department, appointment_date, appointment_time)
        )
        """)

def today_local():
    return datetime.now(TZ).date()

def clean_phone(value):
    digits = re.sub(r"\D", "", value)
    if len(digits) == 10:
        return digits
    if len(digits) == 12 and digits.startswith("91"):
        return digits[2:]
    return None

def parse_date(value):
    value = value.strip()
    for fmt in ("%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            pass
    return None

def parse_time(value):
    value = value.strip().upper().replace(".", ":")
    for fmt in ("%I:%M %p", "%I %p", "%H:%M"):
        try:
            return datetime.strptime(value, fmt).time()
        except ValueError:
            pass
    return None

def response(text, done=False, booking=None):
    return {"reply": text, "completed": done, "booking": booking}

def new_state():
    return {"step": "name", "data": {}}

@app.on_event("startup")
def startup():
    init_db()

@app.get("/")
def home():
    return FileResponse("static/index.html")

@app.get("/api/health")
def health():
    return {"status": "ok", "app": APP_NAME, "timezone": "Asia/Kolkata"}

@app.post("/api/chat")
def chat(req: ChatRequest):
    state = sessions.setdefault(req.session_id, new_state())
    msg = req.message.strip()
    low = msg.lower()
    data = state["data"]

    # Start/restart conversation
    if low in ("restart", "start", "শুরু", "নতুন করে") or low in ("hi", "hello", "হ্যালো", "নমস্কার") and state["step"] == "name":
        sessions[req.session_id] = new_state()
        return response(
            "নমস্কার! Dilkusha Clinic-এ স্বাগতম। আমি আপনার Appointment বুক করতে সাহায্য করব।\n\nআপনার সম্পূর্ণ নাম কী?"
        )

    if state["step"] == "name":
        if len(msg) < 2 or msg.isdigit():
            return response("দয়া করে আপনার সঠিক নামটি লিখুন।")
        data["patient_name"] = msg[:100]
        state["step"] = "phone"
        return response("ধন্যবাদ, " + data["patient_name"] + "। আপনার ১০ সংখ্যার মোবাইল নম্বরটি লিখুন।")

    if state["step"] == "phone":
        phone = clean_phone(msg)
        if not phone:
            return response("সঠিক ১০ সংখ্যার ভারতীয় মোবাইল নম্বর লিখুন।")
        data["phone"] = phone
        state["step"] = "department"
        return response("কোন Department-এ Appointment চান?\n\n1. General Medicine\n2. ENT Specialist\n3. Child Specialist\n\nএকটি Department-এর নাম লিখুন।")

    if state["step"] == "department":
        selected = None
        for department, words in DEPARTMENTS.items():
            if any(word in low for word in words):
                selected = department
                break
        if not selected:
            return response("দয়া করে এই তিনটির মধ্যে একটি বেছে নিন: General Medicine, ENT Specialist অথবা Child Specialist।")
        data["department"] = selected.title() if selected != "ent" else "ENT Specialist"
        state["step"] = "date"
        tomorrow = today_local() + timedelta(days=1)
        return response(
            f"আপনি {data['department']} নির্বাচন করেছেন।\n"
            f"কোন তারিখে Appointment চান? DD-MM-YYYY ফরম্যাটে লিখুন।\n"
            f"মনে রাখবেন, Appointment কমপক্ষে আগামীকাল থেকে বুক করা যাবে। উদাহরণ: {tomorrow.strftime('%d-%m-%Y')}"
        )

    if state["step"] == "date":
        chosen = parse_date(msg)
        if not chosen:
            return response("তারিখটি বুঝতে পারিনি। DD-MM-YYYY ফরম্যাটে লিখুন, যেমন 15-12-2026।")
        if chosen <= today_local():
            return response("দুঃখিত, আজকের বা অতীতের তারিখে Appointment নেওয়া যাবে না। আগামীকাল বা তার পরের কোনো তারিখ দিন।")
        data["appointment_date"] = chosen.isoformat()
        state["step"] = "time"
        return response("কোন সময়ে Appointment চান? 24-hour ফরম্যাটে লিখুন, যেমন 10:30 অথবা 17:00। Clinic-এর নির্দিষ্ট সময় ফোন করে নিশ্চিত করে নেবেন।")

    if state["step"] == "time":
        chosen_time = parse_time(msg)
        if not chosen_time:
            return response("সময়টি বুঝতে পারিনি। 24-hour ফরম্যাটে লিখুন, যেমন 10:30 বা 17:00।")
        data["appointment_time"] = chosen_time.strftime("%H:%M")
        state["step"] = "confirm"
        date_text = datetime.strptime(data["appointment_date"], "%Y-%m-%d").strftime("%d-%m-%Y")
        return response(
            "আপনার Appointment-এর তথ্য:\n\n"
            f"নাম: {data['patient_name']}\nমোবাইল: {data['phone']}\n"
            f"Department: {data['department']}\nতারিখ: {date_text}\nসময়: {data['appointment_time']}\n\n"
            "বুকিং নিশ্চিত করতে YES লিখুন। পরিবর্তন করতে RESTART লিখুন।"
        )

    if state["step"] == "confirm":
        if low in ("yes", "হ্যাঁ", "জি", "confirm", "নিশ্চিত"):
            try:
                with db() as conn:
                    row = conn.execute(
                        "SELECT COALESCE(MAX(serial_no), 0) + 1 AS next_serial FROM appointments WHERE appointment_date = ?",
                        (data["appointment_date"],)
                    ).fetchone()
                    serial = int(row["next_serial"])
                    conn.execute("""
                        INSERT INTO appointments
                        (serial_no, patient_name, phone, department, appointment_date, appointment_time, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    """, (
                        serial, data["patient_name"], data["phone"], data["department"],
                        data["appointment_date"], data["appointment_time"],
                        datetime.now(TZ).isoformat()
                    ))
                booking = {
                    "serial_no": serial,
                    "patient_name": data["patient_name"],
                    "phone": data["phone"],
                    "department": data["department"],
                    "appointment_date": data["appointment_date"],
                    "appointment_time": data["appointment_time"]
                }
                sessions[req.session_id] = new_state()
                return response(
                    f"আপনার Appointment Request সফলভাবে সংরক্ষিত হয়েছে!\n\n"
                    f"Serial Number: {serial}\n"
                    f"নাম: {booking['patient_name']}\n"
                    f"Department: {booking['department']}\n"
                    f"তারিখ: {datetime.strptime(booking['appointment_date'], '%Y-%m-%d').strftime('%d-%m-%Y')}\n"
                    f"সময়: {booking['appointment_time']}\n\n"
                    "Clinic-এর পক্ষ থেকে ফোনে সময় ও Doctor-এর availability নিশ্চিত করা হবে। ধন্যবাদ।",
                    True, booking
                )
            except sqlite3.IntegrityError:
                state["step"] = "time"
                return response("এই Department-এর ওই সময়টি ইতিমধ্যে বুক করা আছে। অনুগ্রহ করে অন্য সময় লিখুন।")
        if low in ("restart", "পরিবর্তন", "না"):
            sessions[req.session_id] = new_state()
            return response("ঠিক আছে, নতুন করে শুরু করছি। আপনার সম্পূর্ণ নাম কী?")
        return response("বুকিং নিশ্চিত করতে YES লিখুন অথবা নতুন করে শুরু করতে RESTART লিখুন।")

    sessions[req.session_id] = new_state()
    return response("চলুন নতুন করে শুরু করি। আপনার সম্পূর্ণ নাম কী?")

@app.get("/api/admin/appointments")
def list_appointments(x_admin_key: str | None = Header(default=None)):
    if not x_admin_key or x_admin_key != ADMIN_KEY:
        raise HTTPException(status_code=401, detail="Invalid admin key")
    with db() as conn:
        rows = conn.execute("""
            SELECT serial_no, patient_name, phone, department, appointment_date,
                   appointment_time, created_at
            FROM appointments ORDER BY appointment_date DESC, serial_no ASC
        """).fetchall()
    return {"appointments": [dict(row) for row in rows]}

@app.get("/api/admin/appointments.csv")
def appointments_csv(x_admin_key: str | None = Header(default=None)):
    if not x_admin_key or x_admin_key != ADMIN_KEY:
        raise HTTPException(status_code=401, detail="Invalid admin key")
    import csv
    from io import StringIO
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(["Serial", "Patient", "Phone", "Department", "Date", "Time", "Created"])
    with db() as conn:
        rows = conn.execute("""
            SELECT serial_no, patient_name, phone, department, appointment_date,
                   appointment_time, created_at
            FROM appointments ORDER BY appointment_date DESC, serial_no ASC
        """).fetchall()
    for row in rows:
        writer.writerow(list(row))
    from fastapi.responses import Response
    return Response(content=output.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=appointments.csv"})
