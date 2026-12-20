# LearnMate architecture (implemented vs planned)

## Implemented (Milestone 1)
- `frontend/` Next.js 15 (App Router, TypeScript). `/api/*` is proxied to FastAPI via `next.config.ts` rewrites.
- `backend/` FastAPI modular monolith: `api/` (routes) -> `core/` (config, DB session) -> `models/` (SQLAlchemy 2.0) with `schemas/` (Pydantic).
- PostgreSQL 16 (docker-compose, dev only). Schema managed by Alembic; naming convention set on `Base.metadata`.
- Tables: users, user_preferences, learning_modules, concepts, exercises, submissions, learner_progress, tutoring_sessions, tutoring_messages. Per-user records cascade on user deletion (supports "delete my history").
- `GET /api/health`: 200 when DB reachable, 503 `degraded` otherwise.

## Decisions
| Decision | Reason |
|---|---|
| Sync SQLAlchemy + psycopg 3 | Simpler than async; sufficient for a research prototype |
| Integer PKs, JSON columns for test cases/misconceptions/results | Simple; promote to tables only if queried relationally |
| Enum-like fields as strings + named CHECK constraints | Avoids PG enum migration pain; still validated by the DB |
| Settings require `DATABASE_URL` (no default) | No default credentials |
| Tailwind, shadcn/ui, Monaco, Recharts deferred | Not needed until the UI milestones; avoids unused dependencies |

## Planned (not implemented)
Each lives under `backend/app/` when built: `code_analysis/` (AST), `learner_model/`, `tutoring/` (decision engine, separate from LLM), `retrieval/` (RAG), LLM provider interface, auth.
Code execution: a separate, ephemeral Docker container per run (no network, CPU/memory/time limits, read-only FS), launched by the backend. The backend process never runs student code. This needs a host with Docker access; if the deployment target lacks it, a hosted sandbox service will be proposed instead of unsafe execution.
