# ApplyFlow AI

**Smarter applications. Transparent automation.**

A job application assistant being built for the Replit Internship Challenge: **Build an App that Shows Its Work**. The planned product combines evidence-based resume/job analysis with a live execution diagram that exposes actual backend steps, failures, bounded retries and checkpoint recovery.

## Current release: Phase 2 — Durable development engine

This is a verified foundation plus durable PostgreSQL-backed execution engine, **not the completed job assistant**. Development stops after Phase 2 for review.

### Works now

- React/Vite/strict TypeScript app with React Router, responsive/collapsible navigation, light/dark/system theme and accessible loading/error states.
- Overview, architecture documentation, service status and session settings pages.
- Real Python/FastAPI API and PostgreSQL persistence through SQLAlchemy 2.
- Versioned Alembic migration for anonymous sessions.
- Random per-browser session cookies, hashed session tokens at rest, expiry, owner-scoped preferences and CSRF-protected update/delete.
- Process health, schema-aware readiness, typed OpenAPI-generated client, safe errors, structured request logs and request IDs.
- Backend PostgreSQL integration/unit tests and frontend Vitest tests.
- API-only creation/list/detail/steps/history/retry/resume/cancel for deterministic development fixtures.
- Standalone worker, renewable fenced leases, eight atomic checkpoints, persisted retry timing, actual timeouts, cancellation, crash recovery and ordered events.
- Real subprocess-kill/restart, concurrency, rollback, owner-isolation and idempotency verification.

### Intentionally not enabled

Resume upload/parsing, real analysis workflows, external AI, compatibility scoring, SSE/live React Flow, tracking applications and public reliability lab. Their navigation destinations explain later-phase scope. The workflow diagram is static architecture documentation; synthetic execution is available through the REST API, not the form or graph.

## Quick start on Replit

The project includes Node.js 24 and Python 3.12. PostgreSQL credentials are provided by Replit through `DATABASE_URL`; do not paste them into source code.

```bash
pnpm install --frozen-lockfile
uv sync --frozen
python -m backend.migrate
```

Run the configured API and ApplyFlow frontend workflows. The managed workflows inject their assigned `PORT` and `BASE_PATH`. Do not run the old Express server in parallel.

Frontend route: `/`. API: `/api`. Interactive FastAPI docs: `/api/docs`.

The package commands behind those workflows are:

```bash
pnpm --filter @workspace/api-server run dev
pnpm --filter @workspace/applyflow run dev
python -m backend.app.workflows.worker
```

For non-Replit local development, provide PostgreSQL through environment variables and set the API `PORT` and frontend `PORT`/`BASE_PATH` appropriately. The services need a same-origin path router for `/api` and `/`. Secure cookies require HTTPS; `COOKIE_SECURE=false` is permitted only for local HTTP development and changes the cookie name to an unprefixed local cookie. Do not disable cookie security in preview or production.

## Configuration

See `.env.example` for non-sensitive settings. Pydantic reads the process environment, not an automatically loaded `.env` file.

| Variable | Meaning |
| --- | --- |
| `DATABASE_URL` | Required PostgreSQL connection, supplied securely by Replit. |
| `PORT` | Managed service listening port. |
| `APP_ENVIRONMENT` | `development` (default), `test`, or `production`. |
| `COOKIE_SECURE` | `true` by default. |
| `SESSION_DAYS` | Default 7, permitted 1–30. |
| `MAX_REQUEST_BYTES` | Phase 1 API body limit, default 32768. Uploads are not enabled. |
| `SESSION_CREATION_LIMIT` | New anonymous sessions per observed address/hour, default 15. |

No AI key is needed. No resume content is collected or sent externally. All current processing is explicitly labeled deterministic development markers. See [worker settings and supervision](docs/deployment.md) and [API payloads](docs/api.md).

## Verify

```bash
python -m pytest backend/tests -q
python -m alembic -c backend/alembic.ini check
pnpm --filter @workspace/applyflow test
pnpm run typecheck
python -m scripts.export_workflow_contract
pnpm --filter @workspace/api-spec run codegen
```

For production compilation, the frontend requires its managed environment:

```bash
BASE_PATH=/ PORT=22185 pnpm --filter @workspace/applyflow run build
pnpm --filter @workspace/api-server run build
```

The port above is the current frontend service assignment; use the service's actual managed environment if it changes.

Backend tests use **real PostgreSQL**. Foundation tests use savepoints/rollback; workflow/process tests use isolated committed owners/queues with cascading cleanup. They never truncate shared tables or use a second database. Migrate development first. Coverage includes all eight required durability scenarios; see [reliability evidence](docs/reliability.md).

See `PROGRESS.md` for actual commands/results. No browser end-to-end run is claimed; unchanged session forms are covered by prior foundation checks, and the new engine is verified through PostgreSQL, HTTP tests, subprocesses, logs and screenshots.

## API and architecture

- [Implementation plan and phase gates](PLAN.md)
- [Architecture and trade-offs](docs/architecture.md)
- [Relational design](docs/database.md)
- [API contracts](docs/api.md)
- [Implemented workflow lifecycle](docs/workflow.md)
- [Reliability evidence and limitations](docs/reliability.md)
- [Security and privacy](docs/security.md)
- [Deployment compatibility](docs/deployment.md)

The client contract in `lib/api-spec/openapi.yaml` generates TanStack Query hooks. The FastAPI schemas validate server requests/responses. Regenerate the client after any contract change.

## Database migrations and publishing

SQLAlchemy/Alembic owns application tables. Apply development migrations explicitly with `python -m backend.migrate`; never use the unused Drizzle starter to manage these tables.

Do not add migrations to production startup or deployment builds. Replit Publish applies the managed development-to-production schema diff. Runtime readiness checks required table/column availability rather than relying on Alembic version-row data.

**Not published as the challenge submission.** No public deployment URL is claimed. Phase 8 includes user-initiated publishing and verification. A Reserved VM is the proposed production compute target for the worker; development workflow supervision does not establish production readiness. The API remains stateless between database-backed requests.

## Privacy and limitations

Anonymous sessions are browser-specific, expire, and cannot be recovered after cookie loss. Settings deletes the session, preferences and all owned workflow checkpoints/history, fences active workers and starts fresh. This is not account login, and private resume functionality is not enabled.

The session-creation limiter is a bounded-memory, single-instance guard; reverse proxies may share addresses. Production abuse controls, retention cleanup and supported account authentication must be evaluated before enabling private data and paid provider calls. No exactly-once external processing or guaranteed factual AI output is promised.

## Next review gate

Review **Phase 2 — Durable workflow engine** and its verification report. Phase 3 resume/job/AI work requires separate approval; no later phase starts automatically.
