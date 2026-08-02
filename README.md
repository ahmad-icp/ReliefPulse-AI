# ReliefPulse AI

> **Every distress signal. The right response.**

ReliefPulse AI is a multilingual, human-supervised disaster-relief coordination platform. The current foundation provides structured public intake, privacy-safe tracking, authenticated coordinator review, corrections, verification, explainable duplicate candidates, and immutable status/audit events.

## Architecture

The system is a Next.js and FastAPI modular monolith backed by PostgreSQL and Redis. AI is intentionally outside the operational Phase 1 path; a provider-neutral interface and deterministic mock allow later integration without browser calls or domain restructuring.

- [Approved system architecture](docs/ReliefPulse_AI_Architecture.md)
- [Phase 1 architectural decisions](docs/decisions.md)
- Interactive API documentation: `http://localhost:8000/docs`

## Prerequisites

- Docker Engine with Docker Compose v2 (recommended)
- Or Node.js 22+, npm 11+, Python 3.12+, and PostgreSQL 17 for native development

## Environment setup

```bash
cp .env.example .env
# Replace POSTGRES_PASSWORD and SECRET_KEY before starting the stack.
```

Production startup validates the secret and rejects example database credentials. Never commit `.env`.

## Local startup

```bash
docker compose up -d postgres redis
docker compose run --rm api alembic upgrade head
docker compose run --rm api python -m app.seed
docker compose up --build api web
```

Migrations are explicit rather than hidden in application startup. From a native Python environment, run `cd apps/api && alembic upgrade head`; create a migration with `alembic revision --autogenerate -m "description"`.

## Development login

The explicit seed command creates this **development-only** account:

- Email: `coordinator@reliefpulse.local`
- Password: `ReliefPulseDev!2026`

No production account is created automatically.

## URLs and ports

| Service | URL |
| --- | --- |
| Public web app | http://localhost:3000 |
| Coordinator operations | http://localhost:3000/operations |
| FastAPI / OpenAPI | http://localhost:8000/docs |
| Liveness / readiness | http://localhost:8000/api/v1/health/live and `/ready` |
| PostgreSQL / Redis | localhost:5432 / localhost:6379 |

## Verification commands

```bash
# Backend
cd apps/api
python -m pip install -r requirements-dev.txt
ruff check . && ruff format --check . && mypy app
pytest
alembic upgrade head && alembic check
pip-audit -r requirements.txt

# Frontend (repository root)
npm ci
npm run lint
npm run typecheck
npm test
npm run build
npm audit --audit-level=high
```

The critical browser flow lives in `tests/e2e/manual-workflow.spec.ts` and is intended to run against the Compose stack in CI or a development machine with Playwright installed.

## API conventions

All operational endpoints use `/api/v1`. Write operations use typed Pydantic schemas; report creation and verification require `Idempotency-Key`. Responses include `X-Request-ID`; domain failures use `{ "error": { "code", "message", "retryable", "request_id" } }`. Coordinator cases use cursor pagination, integer record versions, and bearer authentication. Database entities are mapped to explicit response schemas.

## Troubleshooting

- **Readiness returns 503:** verify PostgreSQL is healthy and `DATABASE_URL` matches `.env`; use `docker compose logs postgres api`.
- **Coordinator cannot sign in:** apply migrations and run the explicit seed command again.
- **Browser cannot reach API:** check `NEXT_PUBLIC_API_URL` and `CORS_ORIGINS`, then rebuild the web image because public variables are embedded at build time.
- **Stale version conflict:** reload the case before reapplying corrections; this prevents coordinators from overwriting each other.

## Current phase and limitations

Phase 1 plus the second recommended follow-up now includes deterministic, candidate-only duplicate detection and recorded coordinator link/dismiss decisions. It deliberately excludes live Qwen, speech, embeddings, maps, notifications, offline synchronization, resource inventory, matching, and dispatch. It does not automatically merge households or reject aid eligibility. Docker-backed integration and end-to-end tests require a host with Docker, which is the supported reproducible environment.

Recommended next scope: transparent deterministic triage, inventory/resource matching with transactional reservations, field assignments, and richer database-backed integration and browser workflow coverage before any live AI provider is enabled.
