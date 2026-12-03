# ApplyFlow AI

An observable, fault-tolerant job application assistant for the Replit Internship Challenge, **Build an App that Shows Its Work**.

## Current scope and user instructions

- **Stop after Phase 1 for user review. Do not begin Phase 2 without their approval.**
- Read `PLAN.md` for phase gates and `PROGRESS.md` for actual verification results.
- Preserve the preferred React/TypeScript/Vite + Python/FastAPI/Pydantic + SQLAlchemy 2/Alembic + PostgreSQL stack.
- Never substitute decorative fake execution, dashboard metrics or simulated production AI for working backend behavior.
- The eventual public demo may use clearly labeled deterministic adapters, but must use the real persistent workflow engine.
- Do not submit applications or mark them Applied automatically.

## Run and verify

- `pnpm --filter @workspace/api-server run dev` — starts FastAPI on managed `PORT`.
- `pnpm --filter @workspace/applyflow run dev` — starts the React frontend.
- `python -m backend.migrate` — explicit **development-only** Alembic upgrade.
- `python -m pytest backend/tests -q` — PostgreSQL-backed foundation tests; all created test data rolls back.
- `pnpm --filter @workspace/applyflow test` — frontend Vitest tests.
- `pnpm run typecheck` — workspace TypeScript/Python syntax checks.
- `pnpm --filter @workspace/api-spec run codegen` — regenerate API hooks/schemas after contract changes.
- `uv sync --frozen` — install locked Python dependencies.

Use managed artifact workflows for the actual servers. Do not create duplicate workflows.

## Structure

- `artifacts/applyflow/`: React frontend at `/`.
- `backend/app/`: FastAPI routes, configuration/security, session service and SQLAlchemy persistence.
- `backend/migrations/`: Alembic development migration source.
- `backend/tests/`: validation, isolation, CSRF, readiness and persistence tests.
- `artifacts/api-server/package.json`: existing managed API service commands launch Python from the repository root.
- `lib/api-spec/openapi.yaml`: frontend API contract; generated client is in `lib/api-client-react/`.
- `docs/`: architecture, API, database, workflow, security and deployment decisions.

## Operational decisions

- `/api/*` and `/` share one public origin; no custom API hostname or permissive CORS.
- Phase 1 uses isolated random anonymous sessions, not a password/login system. The cookie is HttpOnly/Secure/SameSite=Lax. Never expose its token to JavaScript or logs.
- PostgreSQL session settings prove ownership and persistence; they do not imply job workflows are enabled.
- SQLAlchemy/Alembic owns application tables. The unused Drizzle scaffold is not the schema source of truth; do not run its push command over these tables.
- No schema mutation at API startup or deploy build. Replit Publish handles managed production schema changes; development migrations are explicit or run through the development post-merge hook.
- Readiness checks the actual required schema, not Alembic version-row contents, which Publish does not migrate as data.
- The current foundation API is stateless between requests; the future durable worker should use Reserved VM compute, leases and checkpoints.
- Python dependencies are pinned in `pyproject.toml` and `uv.lock`; keep the direct-dependency `backend/requirements.txt` aligned if changing them.
- `scripts/post-merge.sh` installs frozen dependencies and applies development Alembic migrations.

## Limits

No workflow engine, upload, AI processing, SSE, tracker or reliability demo is implemented in Phase 1. Anonymous sessions expire and cannot be recovered on other devices or after cookie loss. Rate limiting is a bounded single-process guard. Production publishing and public-URL verification are deferred until the later deployment phase.
