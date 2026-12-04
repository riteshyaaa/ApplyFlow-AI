# ApplyFlow AI — implementation plan

## Scope and review gates

Build an observable, fault-tolerant job application assistant for the Replit Internship Challenge, “Build an App that Shows Its Work.”

**The subsequent Phase 2 brief authorized the durable engine. This delivery stops after Phase 2 for review.** Phase 1 is retained; Phase 3 resume/AI processing, SSE/React Flow, tracker, public reliability lab and publishing remain unauthorized. Never present planned behavior as working behavior.

## Phase 0 — design before application code

- [x] Review the complete supplied brief, including its final stop instruction.
- [x] Define architecture, API boundaries, relational design, lifecycle, security risks, and failure scenarios.
- [x] Assess Replit compatibility using official documentation.
- [x] Define phased acceptance criteria below.
- [x] Write this plan and initial architecture documentation.

### MVP

The first usable product (later phases) must accept a resume and job description, persist a run and its checkpoints in PostgreSQL, perform evidence-based compatibility analysis, stream actual execution to React Flow, demonstrate bounded retries and interruption recovery, and offer an isolated, labeled public demo. Never submit applications automatically.

## Phase 1 — foundation (completed baseline)

1. Scaffold a strict TypeScript React/Vite frontend and Python/FastAPI API.
2. Configure Pydantic settings with required PostgreSQL connectivity and no embedded credentials.
3. Add SQLAlchemy 2 models and a version-controlled Alembic development migration.
4. Establish securely isolated anonymous sessions using random opaque cookies, hashed identifiers in PostgreSQL, expiry, and CSRF protection.
5. Build the product navigation and foundation overview, architecture, system-status, and session-settings surfaces. Future product areas must disclose that they are unavailable.
6. Add health/readiness endpoints, typed API client generation, request IDs, safe error handling, and test infrastructure.
7. Verify startup, database readiness, persistence, isolated ownership, CSRF, configuration validation, frontend typecheck, and production compilation.

### Phase 1 acceptance criteria

- Frontend loads through the project preview with responsive navigation and accurate scope labels.
- FastAPI serves `/api/v1/health`, `/api/v1/ready`, `/api/docs`, and `/api/openapi.json`.
- Health does not depend on the database; readiness verifies connectivity and the required schema without leaking operational details.
- An Alembic migration creates the foundation table with database constraints; migration errors fail explicitly.
- Two independent cookie jars receive different sessions and cannot read or change one another's settings.
- Session settings survive refresh and API process restart.
- Session cookies are HttpOnly, Secure, SameSite=Lax; state-changing requests require an owner-bound CSRF token.
- Invalid requests and backend failures produce sanitized structured errors with a request ID.
- Backend tests, frontend tests, typecheck, and build results are recorded honestly in `PROGRESS.md`.
- No later-phase feature is accidentally enabled or falsely advertised as implemented.
- Phase 1 report includes files, decisions, commands, tests, limitations, issues, acceptance status, and next phase.

## Phase 2 — implemented and verified

- [x] Preserve the 42-test backend / 10-test frontend baseline.
- [x] Add PostgreSQL runs, steps, attempts and ordered events through Alembic.
- [x] Implement explicit state transitions, a standalone worker, SKIP LOCKED claims, renewable leases and generation fencing.
- [x] Execute eight deterministic development steps through a replaceable structured adapter.
- [x] Persist atomic checkpoints/final result, bounded retries, deadlines, cancellation and recovery.
- [x] Expose session/CSRF-protected owner-scoped REST creation/list/detail/steps/history/retry/resume/cancel.
- [x] Prove scenarios A–H against real PostgreSQL, including actual process kill/restart and competing worker processes.
- [x] Retain truthful frontend availability; do not enable Phase 3/4/5/6/8 features.

The current report is in `PROGRESS.md`. Stop for review before Phase 3.

## Phase roadmap

| Phase | Scope | Acceptance gate |
| --- | --- | --- |
| 2 — workflow engine (implemented) | Runs, steps, attempts, transitions, standalone worker, leases/fencing, checkpoints/events, retries, cancellation and restart recovery using deterministic adapters. | Passed PostgreSQL and real-subprocess verification; see Phase 2 report. |
| 3 — core processing | PDF/TXT parsing, pasted job input, allowlisted safe URL retrieval, evidence extraction, weighted scoring, real AI adapter plus labeled deterministic demo, schema validation and final persistence. | Known fixtures produce explainable normalized scores; unsupported claims are flagged; file/URL limits and provider failures are tested. |
| 4 — live execution | React Flow, SSE replay cursors, deduplication, timeline, inspector, accessible list alternative, cancellation/resume/retry and historical replay. | Actual backend state drives every node; refresh/reconnect loses no events; replay is visibly distinct from live mode. |
| 5 — productivity | Editable results, tracker CRUD, filters, actual persisted dashboard aggregates, copy and Markdown/JSON export, architecture page. | Owner-isolated create/edit/delete and exports work; Applied requires explicit confirmation; duplicate normalized job URLs are prevented. |
| 6 — reliability lab | Public sample data, isolated per-run adapter failures and recovery demonstrations. | Every specified scenario uses the real worker, database and timings; simulated failures/content are labeled. |
| 7 — quality | Security, authorization, privacy, accessibility, responsive layout and database integrity review; automated coverage. | Critical/high issues resolved; tests demonstrate ownership, SSRF boundaries and durable execution behavior. |
| 8 — publishing | Production configuration, worker startup, reviewer instructions, README, submission description, public demo. | User publishes; actual public URL, SSE, retry/recovery, persistence and isolation are verified. No success claim before verification. |

## Failure scenarios to validate in later phases

- AI timeout, rate limit with Retry-After, permanent authorization/provider failure, invalid JSON and unsupported generated claims.
- Retrieval failure transitions to WAITING_FOR_INPUT without losing resume/form state.
- Worker lease expires after interruption; another owner resumes only incomplete steps.
- Browser disconnect/reconnect replays persisted events in event-ID order.
- Duplicate POST uses an owner-scoped idempotency key; final persistence has a unique run constraint.
- Cancellation during retry waits and long operations is honored where transport permits.

## Compatibility decision

Retain React/Vite/TypeScript, Python/FastAPI/Pydantic, SQLAlchemy, Alembic and PostgreSQL. The existing shared API service is a scaffold, not an implemented product; its package commands will launch FastAPI instead of introducing a second competing backend. React Router will be used for navigation as requested.

Use one public origin with `/api` routed to FastAPI and `/` to the frontend. A Reserved VM is the planned production target once the persistent worker exists. Development migrations are explicit. Replit-managed production schema changes go through Publish, not startup migration scripts. See `docs/deployment.md` for sources, constraints and open verification items.
