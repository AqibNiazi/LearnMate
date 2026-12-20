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
