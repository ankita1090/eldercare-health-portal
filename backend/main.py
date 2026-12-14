import os
import random
import uuid
from datetime import datetime, timezone
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Response, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr, Field

from auth import create_access_token, get_current_user
from db import get_conn, hash_password, init_db, seed_vitals_for_user, verify_password

load_dotenv()

app = FastAPI(title="Elderly Healthcare Portal API")

CLIENT_URL = os.getenv("CLIENT_URL", "http://localhost:5173")
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"

app.add_middleware(
    CORSMiddleware,
    allow_origins=[CLIENT_URL, "http://127.0.0.1:5173",
                   "http://localhost:5174"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    init_db()


# --- Request Schemas ---
class RegisterRequest(BaseModel):
    fullName: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=100)
    age: int = Field(..., ge=18, le=120)
    mobile: str = Field(..., min_length=7, max_length=20)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1)


class BookingRequest(BaseModel):
    visitDate: str = Field(..., min_length=4)
    timeSlot: str = Field(..., min_length=3)
    careType: str = Field(..., min_length=2)
    notes: str = ""


def _set_auth_cookie(response: Response, user: dict):
    token = create_access_token(
        {"id": user["id"], "fullName": user["fullName"], "email": user["email"]}
    )
    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        samesite="lax",
        secure=COOKIE_SECURE,
        max_age=60 * 60 * 24,
        path="/",
    )


def _compute_status(hr: int, spo2: int) -> str:
    if hr > 100 or hr < 50 or spo2 < 94:
        return "WARNING"
    return "NORMAL"


# --- Auth Endpoints ---
@app.post("/api/auth/register", status_code=status.HTTP_201_CREATED)
def register(data: RegisterRequest, response: Response):
    email = data.email.strip().lower()
    conn = get_conn()
    try:
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists.",
            )

        user_id = f"usr_{uuid.uuid4().hex[:8]}"
        conn.execute(
            """
            INSERT INTO users (id, fullName, email, passwordHash, age, mobile)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                data.fullName.strip(),
                email,
                hash_password(data.password),
                data.age,
                data.mobile.strip(),
            ),
        )
        seed_vitals_for_user(conn, user_id, prefix=user_id)
        conn.commit()

        user = {
            "id": user_id,
            "fullName": data.fullName.strip(),
            "email": email,
            "age": data.age,
            "mobile": data.mobile.strip(),
        }
        _set_auth_cookie(response, user)
        return {"user": user}
    finally:
        conn.close()


@app.post("/api/auth/login")
def login(data: LoginRequest, response: Response):
    email = data.email.strip().lower()
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if not row or not verify_password(data.password, row["passwordHash"]):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )

        user = {
            "id": row["id"],
            "fullName": row["fullName"],
            "email": row["email"],
            "age": row["age"],
            "mobile": row["mobile"],
        }
        _set_auth_cookie(response, user)
        return {"user": user}
    finally:
        conn.close()


@app.get("/api/auth/me")
def me(current_user: dict = Depends(get_current_user)):
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT id, fullName, email, age, mobile FROM users WHERE id = ?",
            (current_user["id"],),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
        return {"user": dict(row)}
    finally:
        conn.close()


@app.post("/api/auth/logout")
def logout(response: Response):
    response.delete_cookie(key="access_token", path="/")
    return {"message": "Logged out successfully."}


# --- Vitals & Simulate Sync ---
@app.get("/api/vitals")
def get_vitals(current_user: dict = Depends(get_current_user)):
    conn = get_conn()
    try:
        rows = conn.execute(
            """
            SELECT readingId, userId, device, timestamp,
                   heartRateBpm, spo2Percent, steps, sleepHours, status
            FROM vitals
            WHERE userId = ?
            ORDER BY timestamp DESC, rowid DESC
            """,
            (current_user["id"],),
        ).fetchall()
        history = [dict(r) for r in rows]
        latest = history[0] if history else None
        return {"latest": latest, "history": history}
    finally:
        conn.close()


@app.post("/api/vitals/sync", status_code=status.HTTP_201_CREATED)
def simulate_sync(current_user: dict = Depends(get_current_user)):
    conn = get_conn()
    try:
        prev = conn.execute(
            "SELECT steps, sleepHours, device FROM vitals WHERE userId = ? ORDER BY rowid DESC LIMIT 1",
            (current_user["id"],),
        ).fetchone()

        base_steps = prev["steps"] if prev else 1500
        sleep_hours = prev["sleepHours"] if prev else 7.2
        device = prev["device"] if prev else "Fitbit Charge 6"

        # Mix of normal and occasional abnormal readings to test alerts easily
        hr = random.choice([68, 74, 82, 88, 106, 114, 47])
        spo2 = random.choice([98, 97, 96, 95, 92, 91])
        steps = base_steps + random.randint(120, 650)
        timestamp = datetime.now(timezone.utc).isoformat()
        reading_id = f"vit_{uuid.uuid4().hex[:8]}"
        reading_status = _compute_status(hr, spo2)

        record = {
            "readingId": reading_id,
            "userId": current_user["id"],
            "device": device,
            "timestamp": timestamp,
            "heartRateBpm": hr,
            "spo2Percent": spo2,
            "steps": steps,
            "sleepHours": sleep_hours,
            "status": reading_status,
        }

        conn.execute(
            """
            INSERT INTO vitals (
                readingId, userId, device, timestamp,
                heartRateBpm, spo2Percent, steps, sleepHours, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record["readingId"],
                record["userId"],
                record["device"],
                record["timestamp"],
                record["heartRateBpm"],
                record["spo2Percent"],
                record["steps"],
                record["sleepHours"],
                record["status"],
            ),
        )
        conn.commit()
        return {"reading": record}
    finally:
        conn.close()


# --- SOS Trigger ---
@app.post("/api/sos", status_code=status.HTTP_201_CREATED)
def trigger_sos(current_user: dict = Depends(get_current_user)):
    conn = get_conn()
    try:
        latest_vital = conn.execute(
            """
            SELECT heartRateBpm, spo2Percent
            FROM vitals
            WHERE userId = ?
            ORDER BY timestamp DESC, rowid DESC
            LIMIT 1
            """,
            (current_user["id"],),
        ).fetchone()

        hr = latest_vital["heartRateBpm"] if latest_vital else None
        spo2 = latest_vital["spo2Percent"] if latest_vital else None
        triggered_at = datetime.now(timezone.utc).isoformat()

        cur = conn.execute(
            """
            INSERT INTO sos_alerts (userId, heartRateBpm, spo2Percent, triggeredAt, status)
            VALUES (?, ?, ?, ?, 'ACTIVE')
            """,
            (current_user["id"], hr, spo2, triggered_at),
        )
        conn.commit()

        return {
            "alert": {
                "id": cur.lastrowid,
                "userId": current_user["id"],
                "heartRateBpm": hr,
                "spo2Percent": spo2,
                "triggeredAt": triggered_at,
                "status": "ACTIVE",
            }
        }
    finally:
        conn.close()


# --- Nurse Bookings ---
@app.get("/api/bookings")
def list_bookings(current_user: dict = Depends(get_current_user)):
    conn = get_conn()
    try:
        rows = conn.execute(
            """
            SELECT id, userId, visitDate, timeSlot, careType, notes, status, createdAt
            FROM nurse_bookings
            WHERE userId = ?
            ORDER BY id DESC
            """,
            (current_user["id"],),
        ).fetchall()
        return {"bookings": [dict(r) for r in rows]}
    finally:
        conn.close()


@app.post("/api/bookings", status_code=status.HTTP_201_CREATED)
def create_booking(data: BookingRequest, current_user: dict = Depends(get_current_user)):
    conn = get_conn()
    try:
        created_at = datetime.now(timezone.utc).isoformat()
        cur = conn.execute(
            """
            INSERT INTO nurse_bookings (userId, visitDate, timeSlot, careType, notes, status, createdAt)
            VALUES (?, ?, ?, ?, ?, 'CONFIRMED', ?)
            """,
            (
                current_user["id"],
                data.visitDate.strip(),
                data.timeSlot.strip(),
                data.careType.strip(),
                data.notes.strip(),
                created_at,
            ),
        )
        conn.commit()

        return {
            "booking": {
                "id": cur.lastrowid,
                "userId": current_user["id"],
                "visitDate": data.visitDate.strip(),
                "timeSlot": data.timeSlot.strip(),
                "careType": data.careType.strip(),
                "notes": data.notes.strip(),
                "status": "CONFIRMED",
                "createdAt": created_at,
            }
        }
    finally:
        conn.close()