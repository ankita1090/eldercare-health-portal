# ElderCare Health & Vitals Portal

End-to-end prototype for elderly health monitoring, abnormal vitals alerting, emergency SOS triggering, and home nurse visit scheduling.

# Tech Stack

Frontend: React (Vite), React Router, Vanilla CSS (high-contrast elderly-accessible UI)

Backend: Python, FastAPI, SQLite, PyJWT, Passlib/bcrypt

Database: SQLite (eldercare.db, auto-initialized and seeded on startup)

# Project Structure

├── backend/
│   ├── data/seed_vitals.json
│   ├── auth.py
│   ├── db.py
│   ├── main.py
│   ├── requirements.txt
│   └── .env.example
└── frontend/
    ├── src/
    │   ├── pages/ (Login.jsx, Register.jsx, Dashboard.jsx)
    │   ├── api.js
    │   ├── App.jsx
    │   └── App.css
    ├── package.json
    └── .env.example


Local Setup & Run Instructions

Always copy .env.example to .env locally and never commit .env or secret keys.

# 1. Backend Setup

cd backend
python -m venv venv
#Windows:
venv\Scripts\activate
#macOS/Linux:
#source venv/bin/activate

pip install -r requirements.txt
copy .env.example .env
#macOS/Linux: cp .env.example .env

uvicorn main:app --reload --port 8001


# 2. Frontend Setup

cd frontend
npm install
copy .env.example .env
#macOS/Linux: cp .env.example .env

#Set VITE_API_URL=http://localhost:8001/api inside frontend/.env
npm run dev


# Seeded Demo Account

Email: ramesh@example.com

Password: Password123!

# API Endpoints Summary

POST /api/auth/register — Register a new user, hash password with bcrypt, and issue an HttpOnly JWT cookie

POST /api/auth/login — Authenticate with email and password and set an HttpOnly JWT cookie

GET /api/auth/me — Validate active session cookie and return current user profile

POST /api/auth/logout — Clear the authentication cookie

GET /api/vitals — Fetch latest vitals reading and historical readings for the authenticated user

POST /api/vitals/sync — Simulate a wearable sync, insert a new reading, and flag abnormal values (HR > 100 or < 50, SpO2 < 94%)

POST /api/sos — Trigger and store an active SOS alert linked to the user's latest vitals

GET /api/bookings — Fetch scheduled nurse visits for the authenticated user

POST /api/bookings — Create a new home nurse visit booking

# Architectural Decisions, 24-Hour Trade-offs & AI Tool Usage

Architectural Decisions: Used FastAPI with SQLite for fast, reliable local persistence across users, vitals, sos_alerts, and nurse_bookings, paired with JWT authentication stored in HttpOnly cookies rather than localStorage to reduce XSS token risk. Focused the UI on clear typography, high contrast, and straightforward action flows suited for elderly users.

24-Hour Trade-offs: Chose SQLite over an external database server for zero-friction local setup within the 24-hour window, and implemented simulated wearable sync (POST /api/vitals/sync) rather than live third-party hardware/SMS/push integrations so abnormal alerts and SOS flows can be tested deterministically.

Use of AI Tools: Used AI coding assistants to speed up initial scaffolding, debug local port and CORS origin mismatches during development, and refine UI layout and styling. All endpoints, database queries, authentication checks, and end-to-end user flows were manually reviewed and tested.
