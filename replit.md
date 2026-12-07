# ApplyFlow AI

An observable, fault-tolerant job application assistant for the Replit Internship Challenge, **Build an App that Shows Its Work**.

## Current scope and user instructions

- **Phase 6 Reliability Lab is now authorized independently of Phase 5. Preserve Phases 1–4; Phase 5 changes remain partial and unverified. Do not claim Phase 5 complete, start Phase 7, or publish.**
- Read `PLAN.md` for phase gates and `PROGRESS.md` for actual verification results.
- Preserve the preferred React/TypeScript/Vite + Python/FastAPI/Pydantic + SQLAlchemy 2/Alembic + PostgreSQL stack.
- Never substitute decorative fake execution, dashboard metrics or simulated production AI for working backend behavior.
- The eventual public demo may use clearly labeled deterministic adapters, but must use the real persistent workflow engine.
- Do not submit applications or mark them Applied automatically.

## Run and verify

- `pnpm --filter @workspace/api-server run dev` — starts FastAPI on managed `PORT`.
- `pnpm --filter @workspace/applyflow run dev` — starts the React frontend.
- `python -m backend.app.workflows.worker` — standalone durable development worker.
- `python -m backend.migrate` — explicit **development-only** Alembic upgrade.
- `python -m pytest backend/tests -q` — PostgreSQL-backed foundation and workflow tests; rollback fixtures plus isolated committed owners/queues with cascading cleanup.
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
- Phase 2 workflows are synthetic development fixtures only. Engine availability never implies AI or resume processing.
- SQLAlchemy/Alembic owns application tables. The unused Drizzle scaffold is not the schema source of truth; do not run its push command over these tables.
- No schema mutation at API startup or deploy build. Replit Publish handles managed production schema changes; development migrations are explicit or run through the development post-merge hook.
- Readiness checks the actual required schema, not Alembic version-row contents, which Publish does not migrate as data.
- The API remains stateless between requests; the standalone worker uses PostgreSQL queue/leases/checkpoints. Production always-on supervision is deferred and must be verified before publishing.
- Python dependencies are pinned in `pyproject.toml` and `uv.lock`; keep the direct-dependency `backend/requirements.txt` aligned if changing them.
- `scripts/post-merge.sh` installs frozen dependencies and applies development Alembic migrations.

## Limits

Phase 3 real processing and results remain intact. Phase 4 adds run-locked consistent snapshots, bounded session-authorized SSE, a read-only React Flow graph/list, safe step inspection, execution history and client-only historical replay. See `docs/observability.md` for protocol and limits and `docs/processing.md` for processing trust boundaries. Phase 2 synthetic runs remain separately labeled. Phase 5 backend/dashboard work is partial and has not passed its acceptance checks. Phase 6 is authorized for isolated, clearly labeled sample runs that use the real durable worker; never accept arbitrary failure controls or send sample data to live AI. Deletion cascades private results/history and fences active workers. Anonymous sessions remain unrecoverable after cookie loss. Creation quotas are persistent per-owner; session-creation and stream-cap guards are per-process. Production publishing and public-URL verification remain deferred.
