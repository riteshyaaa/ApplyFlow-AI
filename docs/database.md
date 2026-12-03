# Relational database design

## Phase 1 implemented boundary

`af_sessions`: UUID primary key, unique SHA-256 hash of a 256-bit opaque cookie token, owner-bound CSRF secret, workspace name, constrained theme, creation/update/expiry timestamps. Tokens are not stored raw. Session settings are the minimal persistence/ownership proof; they are not job applications.

UTC timezone-aware timestamps are used throughout. An expiry index supports session lifecycle cleanup. Versioned Alembic migrations are explicitly applied to development; application startup never creates tables.

## Planned relationships (Phase 2 onward)

```text
sessions (eventual accounts can own/migrate sessions)
   ├── resumes
   ├── jobs
   ├── workflow_runs → resume + job
   │       ├── workflow_steps → step_attempts
   │       ├── workflow_events → optional step
   │       ├── analysis_results (unique run_id)
   │       └── generated_materials (unique run_id + material_type)
   └── applications → job + run
```

- `resumes`: owner, filename, extracted text, structured JSONB evidence; no original PDF bytes.
- `jobs`: owner, title/company/location, source + normalized URL, text, extracted requirements.
- `workflow_runs`: owner, resume/job, version, owner-scoped idempotency key, state, configuration, timestamps, cancellation request, lease owner/expiry, next attempt time, sanitized error.
- `workflow_steps`: run, unique step key/order, state, attempt count, timestamps/duration, redacted summaries, JSONB checkpoint and sanitized error.
- `step_attempts`: step, unique attempt number, state, measured timing and sanitized error.
- `workflow_events`: ordered bigint ID, run/step, type, sanitized JSONB payload, UTC timestamp; composite run-ID/event-ID index for replay.
- `analysis_results`: unique run, bounded overall score, category scores, requirements with source evidence and recommendations.
- `generated_materials`: run/type, editable content and update timestamp.
- `applications`: owner/job/run, status, notes, explicit application date, follow-up, timestamps; owner/normalized-URL duplicate prevention.

All relationships use foreign keys. Owner/run indexes support lists. History will be paginated. State, duration, attempt, score and status values get check constraints; idempotency and final-result uniqueness are database-enforced.

## Transactions, deletion and concurrency

Run creation and pending steps commit together. A step checkpoint and event should commit together. Final analysis/materials/event/status commit atomically. Worker claims will use PostgreSQL row locks (`FOR UPDATE SKIP LOCKED`) and renewable leases; compare ownership before committing step state.

Session deletion in Phase 1 removes its settings and invalidates its cookie. Later owner-owned records must use explicit cascading deletion policies and cancel running work before deleting personal information. Public demo runs must never share an owner.

## Migration policy

Alembic is the development/source-control migration tool for Python-owned models. Do not use the unused Drizzle scaffold to mutate Python-owned tables. Replit Publish applies development-to-production schema diffs; do not run Alembic upgrade at production startup/build. The readiness check validates required objects, not an Alembic version row, because Publish copies schema changes rather than migration bookkeeping rows.
