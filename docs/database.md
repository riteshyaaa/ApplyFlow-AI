# Relational database design

## Phase 1 implemented boundary

`af_sessions`: UUID primary key, unique SHA-256 hash of a 256-bit opaque cookie token, owner-bound CSRF secret, workspace name, constrained theme, creation/update/expiry timestamps. Tokens are not stored raw. Session settings are the minimal persistence/ownership proof; they are not job applications.

UTC timezone-aware timestamps are used throughout. An expiry index supports session lifecycle cleanup. Versioned Alembic migrations are explicitly applied to development; application startup never creates tables.

## Phase 2 implemented durable tables

Migration `0002_workflow_engine` adds four PostgreSQL tables; foundation migration `0001_foundation` remains unchanged:

| Table | Stored data and constraints |
| --- | --- |
| `af_workflow_runs` | UUID, owner FK, workflow type/version, queue, status, idempotency key/fingerprint, JSONB input/configuration/final_result, UTC lifecycle timestamps, owner/expiry/generation/heartbeat lease, next-attempt deadline, cancellation, sanitized error, last event sequence. Unique(owner_id,idempotency_key); state/counter checks. |
| `af_workflow_steps` | UUID, run FK, key/order, state, lifetime + current-cycle attempt counters, latest timing, fixed safe summaries, JSONB checkpoint, sanitized error. Unique(run,key), unique(run,order); state/counter/duration checks. |
| `af_step_attempts` | UUID, step FK, lifetime attempt number, RUNNING/SUCCEEDED/FAILED/CANCELED/INTERRUPTED, UTC start/end, duration, sanitized error. Unique(step,attempt_number); status/count/duration checks. |
| `af_workflow_events` | Bigint ID, run/optional-step FKs, per-run positive sequence, event type, bounded application-generated JSONB, UTC creation. Unique(run,sequence_number), which also indexes ordered replay. Global IDs can have gaps after rollback. |

Indexes cover queue/status/retry deadline/creation, owner/creation, lease expiry and FK step/run/attempt lookups. All FKs cascade on owner/run/step deletion. A synthetic final result lives on the single run row; real analysis uses the Phase 3 tables below.

The request fingerprint is SHA-256 of canonical sorted typed JSON, including normalized defaults, excluding the idempotency key. Runs reference an owned durable resume; file bytes are never run inputs. Parent owner locking plus a PostgreSQL owner/key unique constraint and conflict-safe insert protect concurrent creation.

Run locking serializes event sequence allocation and all worker/control writes. Claim uses FOR UPDATE SKIP LOCKED. Heartbeats and checkpoint updates check generation + owner + unexpired database-clock lease. Transactions close before adapters execute. Retries persist an absolute deadline and relinquish ownership.

Run creation + eight pending steps + initial events is atomic. Checkpoint + success attempt + step completion + event is atomic. The last checkpoint also commits the single final result + run completion event/state atomically. The failure-injection test raises **after SQL flush but before commit**; no schema or live data damage is used.

Session deletion locks/deletes the owner and uses database cascades for owned data. Worker writes either commit before deletion and are then removed, or fail fencing after deletion. Workers never recreate missing runs. Deletion intentionally removes the associated audit history too.

## Phase 3 implemented processing tables

Migration `0003_processing` retains both previous revisions:

| Table | Data and key constraints |
| --- | --- |
| `af_resumes` | Owner FK, source type, cleaned extracted text, warnings, creation; no original bytes/name. |
| `af_analysis_jobs` | Unique run FK, resume FK, pasted/fetched description reference, source URL, schema version, continuation key/hash. |
| `af_analysis_results` | Run primary/FK, schema version, explicit provider mode, validated profile, job and compatibility JSONB. |
| `af_generated_materials` | Run FK, unique(run,type), bounded validated content/evidence/claims/warnings/review metadata. |
| `af_provider_calls` | Run FK, operation/provider/model, attempt, requested/success/failure status, duration, tokens, safe error code. |

Run ownership covers all indirect records. Final result + materials + checkpoint
+ completion event/state are a single fenced transaction. Deleting a resume
removes linked runs and their private descendants before deleting the input.
Session deletion cascades every table. There is no automatic physical retention
cleanup yet. See [processing.md](processing.md) for privacy and continuation rules.

## Reference relationships (applications remain future)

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

Phases 2–3 implement the transaction/claim/cascade policies above. The conceptual field list is not the migration contract: original filenames and server-saved material edits are intentionally omitted; applications remain future work. Public demo runs must never share an owner.

## Migration policy

Alembic is the development/source-control migration tool for Python-owned models. Do not use the unused Drizzle scaffold to mutate Python-owned tables. Replit Publish applies development-to-production schema diffs; do not run Alembic upgrade at production startup/build. The readiness check validates required objects, not an Alembic version row, because Publish copies schema changes rather than migration bookkeeping rows.
