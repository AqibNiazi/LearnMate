# LearnMate

A human-centered, adaptive AI tutor for novice Python programmers (research prototype).
**Status:** Milestone 1 foundation only (project skeleton, database schema, health check). No tutoring features yet. See `PROGRESS.md` and `docs/architecture.md`.

## Prerequisites
Node 20+, Python 3.11+, Docker (for PostgreSQL).

## Setup
```bash
cp .env.example .env            # edit the password; keep DATABASE_URL in sync
docker compose up -d db         # PostgreSQL on 127.0.0.1:5432

# Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
alembic revision --autogenerate -m "initial schema"   # one-time; commit the generated file
alembic upgrade head
uvicorn app.main:app --reload --port 8000

# Frontend (second terminal)
cd frontend
npm install
npm run dev                     # http://localhost:3000
```
Checks: `curl localhost:8000/api/health`; the home page shows API/database status.

## Tests and checks
```bash
cd backend && pytest            # uses in-memory SQLite, no PostgreSQL needed
cd frontend && npm run typecheck && npm run build
```
