# ApplyFlow AI

ApplyFlow AI is an evidence-first job-search assistant that helps people compare a resume with a job description, understand which qualifications their experience supports, and organize their search. Its durable workflow engine makes analysis progress visible, with checkpoints, retry and recovery behavior, and run history. The Reliability Lab demonstrates real worker behavior—including retries, pause and resume, and cancellation—using fictional samples and deterministic test scenarios. AI processing is optional and consent-gated; Lab samples are never sent to AI, and applications are never submitted automatically. Application tracking and productivity features are partially implemented and still being verified.

## Current development: Phase 6 — Reliability Lab

This is a working resume/job analysis tool on a durable PostgreSQL-backed engine, **not the completed multi-phase product**. Phase 6 is verified in the development workspace; Phase 5 productivity work remains partial and unverified. Nothing is publicly published.

### Works now

- PDF/TXT uploads or pasted resume text; no original file retention.
- Evidence-grounded profiles/job requirements and deterministic explainable compatibility scores.
- Explicitly consented live OpenAI integration or labeled local test mode; no silent substitution.
- Selected human-review-required drafts, persisted results and provider usage.
- New Analysis, real polling, job-text fallback, evidence/results, copy and unsaved local editing.
- [Processing documentation](docs/processing.md) explains limits, privacy, provider setup, scoring and known limitations.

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
- Reliability Lab with fictional samples, fixed server-defined failure scenarios, owner-scoped persistent runs, real-worker recovery, and a link to live execution details. It does not send sample data to live AI.

### Not available or not verified

Phase 5 tracker UI and its required journeys remain incomplete and unverified. Phase 7 security/quality work and public deployment are deferred. The Reliability Lab is verified in development only. No application is submitted or marked Applied automatically. AI does not calculate compatibility scores. The architecture diagram is static documentation; historical synthetic execution remains a separate REST workflow.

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
| `MAX_REQUEST_BYTES` | Default 32768 for ordinary routes; bounded processing/upload overrides apply. |
| `SESSION_CREATION_LIMIT` | New anonymous sessions per observed address/hour, default 15. |

Replit AI Integrations configures server-side OpenAI access without pasting a user key. Live mode requires explicit consent and incurs provider usage; necessary resume/job evidence is sent externally. Explicit local test mode makes no AI requests. See [processing configuration and privacy](docs/processing.md), [worker supervision](docs/deployment.md) and [API payloads](docs/api.md).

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

See `PROGRESS.md` for actual commands/results, including the Phase 3 browser interaction report. Distinguish real local processing, controlled provider fixtures and live external AI verification.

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

Anonymous sessions are browser-specific, expire, and cannot be recovered after cookie loss. Settings deletes all owned resumes, jobs, results, materials, provider records and workflow history, fences active workers and starts fresh. No original uploaded files are retained. Local deletion does not control provider retention; no automated retention purge is implemented.

The session-creation limiter is a bounded-memory, single-instance guard; reverse proxies may share addresses. Production abuse controls, retention cleanup and account authentication remain review requirements despite development per-run budgets. No exactly-once external processing or guaranteed factual AI output is promised.

## Next review gate

Review **Phase 3 — Real processing** and its verification report. Phase 4 remains a proposal only; no later phase or public publishing starts automatically.
