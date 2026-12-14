import json
import sqlite3
from pathlib import Path
import bcrypt

DB_PATH = Path(__file__).resolve().parent / "eldercare.db"
SEED_PATH = Path(__file__).resolve().parent / "data" / "seed_vitals.json"

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))

def seed_vitals_for_user(conn, user_id: str, prefix: str = ""):
    readings = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    for item in readings:
        rid = f"{prefix}_{item['readingId']}" if prefix else item["readingId"]
        conn.execute(
            """
            INSERT OR IGNORE INTO vitals (
                readingId, userId, device, timestamp,
                heartRateBpm, spo2Percent, steps, sleepHours, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                rid,
                user_id,
                item["device"],
                item["timestamp"],
                item["heartRateBpm"],
                item["spo2Percent"],
                item["steps"],
                item["sleepHours"],
                item["status"],
            ),
        )

def init_db():
    conn = get_conn()
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                fullName TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                passwordHash TEXT NOT NULL,
                age INTEGER NOT NULL,
                mobile TEXT NOT NULL,
                createdAt TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS vitals (
                readingId TEXT PRIMARY KEY,
                userId TEXT NOT NULL,
                device TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                heartRateBpm INTEGER NOT NULL,
                spo2Percent INTEGER NOT NULL,
                steps INTEGER NOT NULL,
                sleepHours REAL NOT NULL,
                status TEXT NOT NULL,
                FOREIGN KEY (userId) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS sos_alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                userId TEXT NOT NULL,
                heartRateBpm INTEGER,
                spo2Percent INTEGER,
                triggeredAt TEXT DEFAULT CURRENT_TIMESTAMP,
                status TEXT DEFAULT 'ACTIVE'
            );

            CREATE TABLE IF NOT EXISTS nurse_bookings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                userId TEXT NOT NULL,
                visitDate TEXT NOT NULL,
                timeSlot TEXT NOT NULL,
                careType TEXT NOT NULL,
                notes TEXT,
                status TEXT DEFAULT 'CONFIRMED',
                createdAt TEXT DEFAULT CURRENT_TIMESTAMP
            );
            """
        )

        demo_user = conn.execute("SELECT id FROM users WHERE id = ?", ("usr_elder_01",)).fetchone()
        if not demo_user:
            conn.execute(
                """
                INSERT INTO users (id, fullName, email, passwordHash, age, mobile)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    "usr_elder_01",
                    "Ramesh Sharma",
                    "ramesh@example.com",
                    hash_password("Password123!"),
                    72,
                    "9876543210",
                ),
            )
            seed_vitals_for_user(conn, "usr_elder_01")

        conn.commit()
    finally:
        conn.close()