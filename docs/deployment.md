# Deployment compatibility assessment

## Decision

The preferred stack is compatible: React/Vite, FastAPI/Python, Pydantic, SQLAlchemy 2, Alembic (development migrations) and Replit PostgreSQL. Keep the pnpm workspace for frontend/client tooling and use the existing API service's package commands to launch Python.

Use the path router: `/` → React, `/api/*` → FastAPI, one browser origin, no wildcard credentialed CORS. API binds `0.0.0.0` and its assigned `PORT`. Static production frontend and API run commands are independently declared by their managed services.

## Production target (not published in Phase 1)

**Reserved VM** is the proposed target for the later persistent worker and long-lived SSE. Autoscale may stop idle processes and is unsuitable for assuming an always-on in-process worker. The worker will need leases/checkpoints even on an always-on VM because restarts and external-call ambiguity remain possible.

Phase 1 does not launch a worker or claim SSE support has been verified. Publishing and public-URL verification are Phase 8, after the foundation review and core functionality.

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
- Test proxy SSE streaming, idle heartbeat behavior, replay cursors and cancellation after publishing.
- Verify graceful worker termination, lease expiration and automatic restart recovery on the public application.
- Verify production schema availability and session-cookie behavior in the deployed origin.
- Obtain the actual public URL only after a successful user-initiated publish.

## Official sources reviewed for Phase 0

- [Deployment types / Reserved VM](https://docs.replit.com/features/publishing/deployment-types#reserved-vm)
- [Development and production databases](https://docs.replit.com/features/data-and-storage/development-and-production)

Official documentation identifies Reserved VMs as continuously running compute for always-on API servers and background workers. These sources establish compatibility direction, not proof of this application's eventual deployment behavior.
