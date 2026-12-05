# Deployment compatibility assessment

## Decision

The preferred stack is compatible: React/Vite, FastAPI/Python, Pydantic, SQLAlchemy 2, Alembic (development migrations) and Replit PostgreSQL. Keep the pnpm workspace for frontend/client tooling and use the existing API service's package commands to launch Python.

Use the path router: `/` → React, `/api/*` → FastAPI, one browser origin, no wildcard credentialed CORS. API binds `0.0.0.0` and its assigned `PORT`. Static production frontend and API run commands are independently declared by their managed services.

## Production target (not published in Phase 4)

**Reserved VM** remains the proposed target for the persistent worker and long-lived SSE. Autoscale may stop idle processes and is unsuitable for assuming an always-on in-process worker. The worker needs leases/checkpoints even on an always-on VM because restarts and external-call ambiguity remain possible.

The API streams the existing committed PostgreSQL event log with SSE. Phase 2 launches a separate **development** worker command/workflow. Workflows are development supervision, not proof of production worker supervision. Publishing/public-URL verification remain out of scope for this delivery.

Phase 4 preserves those boundaries. The API and worker both need access to the
same PostgreSQL database and configured AI integration; keep credentials
server-side. `openai`, `pypdf` and `python-multipart` are pinned in pyproject,
requirements and the uv lockfile. The PDF subprocess requires the standard
Python runtime; no OCR or system PDF converter is required by the app.
Apply `0003_processing` only through the existing explicit development migration
path. Do not add startup/build DDL or publish as part of this delivery.

See [processing.md](processing.md) for environment bounds. Keep provider budget,
timeouts and concurrent-run caps conservative. Live AI verification is explicit
and chargeable: `python -m scripts.verify_live_analysis --consent-live-ai`;
optional `--prompt-injection` uses a synthetic adversarial job fixture. It creates
an isolated owner/queue and removes only that owner's data in finally. The script
is not part of automated pytest and does not verify production supervision.

## Development operation

Run the managed API and frontend services, plus the standalone console workflow **ApplyFlow durable worker**:

```bash
python -m backend.app.workflows.worker
# Isolated trusted test queue (not a public HTTP option):
python -m backend.app.workflows.worker --queue my-isolated-queue
# One claim cycle, then exit (retries remain queued):
python -m backend.app.workflows.worker --once
```

The API does not execute queued work if the worker is stopped. Start it again to recover expired leases and claim due runs. SIGTERM/SIGINT stop claims and interrupt the current cooperative operation; SIGKILL relies on persisted lease expiry. Worker UUID changes on every process start.

| Setting | Default / meaning |
| --- | --- |
| WORKFLOW_QUEUE | default; API and worker use the same configured queue. |
| WORKER_POLL_SECONDS | 0.25; bounded idle wait outside transactions. |
| WORKER_LEASE_SECONDS | 15; database-clock renewable lease. |
| WORKER_HEARTBEAT_SECONDS | 2; must be less than half the lease, otherwise worker fails explicitly. |
| WORKFLOW_RUN_LIMIT | 100 retained runs/session. |
| WORKFLOW_CREATION_PER_MINUTE | 20 new runs/session/minute. |
| WORKFLOW_TEST_CONTROLS | false; true only with APP_ENVIRONMENT=test permits trusted internal fault fixtures. Never needed by normal development worker. |
| SSE_POLL_SECONDS | 1; short bounded database poll interval. |
| SSE_HEARTBEAT_SECONDS | 10; SSE comment heartbeat, not a persisted event. |
| SSE_BATCH_SIZE | 100; bounded committed events per poll, maximum 200. |
| SSE_SESSION_LIMIT | 3 concurrent streams per session per API process. |
| SSE_GLOBAL_LIMIT | 20 concurrent streams per API process. |
| SSE_MAX_AGE_SECONDS | 300; clients resnapshot and reconnect after rotation. |

The current deployment target has not been changed or published. Before production, provision an appropriate always-on worker and supervision, verify shutdown/restart behavior on that target and confirm schema/cookie/security settings. Do not assume a development console workflow is automatically deployed.

## Schema and configuration

- PostgreSQL uses `DATABASE_URL` injected by Replit; credentials are never committed or printed.
- Python packages are pinned in the version-controlled requirements file; install them during the artifact build.
- Alembic upgrades are explicit **development** commands only. Runtime startup does not mutate schema.
- Replit-managed production uses Publish's development-schema diff, not custom deploy/startup migrations.
- Readiness checks database connectivity and required table/column availability; no raw dependency detail is exposed publicly.
- Secure cookies require HTTPS (provided through preview/published routing). For direct local development only, explicitly disable secure cookies.
- No original resume files or persistent worker state may depend on ephemeral local disk.

## Open deployment acceptance items

- Confirm Reserved VM service configuration supports API and worker process supervision.
- Development-preview authenticated SSE check (2026-12-05): a cookie-authorized synthetic workflow returned `200 text/event-stream`, `Cache-Control: no-store`, `X-Accel-Buffering: no`, 20 committed events and the terminal close control in approximately 1.03 seconds. This quick run did not remain idle long enough to require a heartbeat; heartbeat behavior is covered by focused integration tests. This is not a public deployment check.
- Replit's deployment documentation reviewed in Phase 4 does not specify SSE buffering or connection-duration guarantees; `X-Accel-Buffering: no` is advisory.
- Test proxy SSE streaming, idle heartbeat behavior, replay cursors and cancellation after publishing.
- Graceful termination, real process kill, lease expiry and restart recovery **passed locally against PostgreSQL**; repeat on the actual public deployment later.
- Verify production schema availability and session-cookie behavior in the deployed origin.
- Obtain the actual public URL only after a successful user-initiated publish.

## Official sources reviewed

- [Deployment types / Reserved VM](https://docs.replit.com/features/publishing/deployment-types#reserved-vm)
- [Development and production databases](https://docs.replit.com/features/data-and-storage/development-and-production)
- [Deployment types](https://docs.replit.com/features/publishing/deployment-types)
- [Port configuration](https://docs.replit.com/features/project-setup/ports)

Official documentation identifies Reserved VMs as continuously running compute for always-on API servers and background workers, but does not specify SSE proxy buffering or connection-duration guarantees. These sources establish compatibility direction, not proof of this application's eventual deployment behavior. The actual development-proxy test result is recorded in PROGRESS.md.
