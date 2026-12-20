# PROGRESS

## Milestone 1: Foundation
Written (files created):
- [x] Repo structure, architecture notes (`docs/architecture.md`)
- [x] FastAPI backend: settings, DB session, 9 SQLAlchemy models, `/api/health`
- [x] Alembic configured (no migration generated yet)
- [x] Next.js TypeScript frontend with backend status page and `/api` proxy
- [x] `.env.example`, `docker-compose.yml` (PostgreSQL), README setup steps

Verified in the authoring sandbox (no network, no Docker, no PostgreSQL, no installed packages):
- [x] Python files compile; JSON/YAML config files parse

NOT yet verified (pending, run on a machine with network + Docker):
- [ ] `pip install` and `pytest` (tests written: health ok/503, 10 model/constraint tests)
- [ ] `alembic revision --autogenerate` + `upgrade head` against PostgreSQL
- [ ] `npm install`, `npm run typecheck`, `npm run build`
- [ ] Frontend + backend running together against real PostgreSQL

## Next
Milestone 2: exercise environment (exercise seed data, Docker-isolated execution, editor, submissions).

## Milestone 2
### Stage 2.0: audit (done)
- Reusable: all 9 models, `get_db`, `api_router`, test fixtures (SQLite), Next.js `/api` proxy, `docker-compose.yml`.
- Missing: exercise metadata columns, seed data, executor, exercise/submission APIs, editor UI, Submission result columns (added in 2.3).
- Not checked: the contents of the local Alembic migration (GitHub shows one commit; the migration may be unpushed).

### Stage 2.1: curriculum and database (written; awaiting local verification)
- `Exercise` gains `slug`, `position`, `learning_objectives`, `examples`, `expected_behavior`, `hints` (needs a new migration).
- 9 modules, 16 concepts, 18 exercises in `backend/app/seed/curriculum_data.py`; pydantic validation; idempotent loader (`python -m app.seed`).
- Executed in sandbox: every reference solution passes all of its tests, and no starter code passes all of them (plain Python subprocess, not Docker).
- NOT executed (needs your machine): `pytest` (new `tests/test_seed.py`), Alembic migration, seeding PostgreSQL.

### Stage 2.2.1: Runner image, settings, and schemas (verified)
- Built `learnmate-python-runner:1` successfully using Python 3.13.6 slim.
- Verified non-root execution (UID/GID 10001).
- Verified read-only runner script and directory permissions.
- Docker smoke tests: 9/9 passed, including stdin, stdout, exceptions, syntax errors, filesystem restrictions, and network isolation.
- Execution-specific backend tests: 38 passed.
- Complete backend test suite: 64 passed.
- Three non-blocking warnings remain: one Starlette deprecation warning and two SQLAlchemy relationship warnings.
- Fixed runner directory permissions to allow traversal without granting write access.
