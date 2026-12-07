# ApplyFlow AI — implementation plan

## Scope and review gates

Build an observable, fault-tolerant job application assistant for the Replit Internship Challenge, “Build an App that Shows Its Work.”

**Phase 6 Reliability Lab is authorized independently of Phase 5.** Preserve Phases 1–4. Phase 5 code exists but is partial and unverified; do not present it as complete. Do not begin Phase 7 or publish. Never present planned behavior as working behavior.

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

The Phase 2 report is retained in `PROGRESS.md`; Phase 3 was subsequently authorized.

## Phase 3 — implementation and verification

- [x] Rerun the 105-backend/10-frontend baseline before editing.
- [x] Add bounded PDF/TXT/pasted text extraction, upload cleanup and durable owner-scoped inputs.
- [x] Add versioned source-grounded profile/job/evidence/result/material schemas.
- [x] Add narrowly allowlisted retrieval and idempotent manual job continuation.
- [x] Add explicit live OpenAI and local deterministic test providers; consent, no SDK retry loops, reserved budgets and safe usage records.
- [x] Calculate normalized 50/20/20/10 evidence scores deterministically; preserve insufficient-information and unverified states.
- [x] Add migration, atomic fenced result/material commits, owned APIs and generated client/Zod contracts.
- [x] Add functional New Analysis, real polling, results, evidence, copy and explicitly unsaved local editing.
- [x] Verify backend reliability, real PDF, controlled provider failures and actual real-analysis worker kill/restart.
- [x] Execute a real configured-provider analysis; record exact scope separately from local fixtures.
- [x] Complete one browser journey: validation, submit, 8/8 actual steps, persisted score/evidence, copy/local edit, reload, mobile navigation and session-deletion privacy.
- [x] Document implementation, acceptance, commands, scenario evidence, limitations and a proposed-only Phase 4.

### Phase 4 — implementation and verification

- [x] Preserve the Phase 3 PostgreSQL processing engine, data and test baseline.
- [x] Add consistent, owner-authorized snapshots with versioned definitions, step/attempt state and safe summaries.
- [x] Stream committed ordered observations over bounded same-origin SSE with replay cursors, cleanup and session revocation.
- [x] Add a read-only React Flow execution page, accessible list, step inspector, bounded event timeline and measured timing.
- [x] Add paginated owner-only history and client-only historical replay.
- [x] Verify real worker retry, interruption/replacement, permanent failure and waiting-input continuation against PostgreSQL.
- [x] Capture one approved synthetic-fixture OpenAI run in the authenticated live graph; record the actual worker/provider completion and delete the temporary session.
- [ ] Complete the remaining authenticated browser journeys and keyboard/accessibility checks; verify public deployed-proxy behavior only after a future authorized publish.
- [x] Document API, architecture, security, deployment boundaries, ADR, and A–K acceptance evidence.

### Phase 5 — partial workspace changes; not verified

The supplied Phase 5 brief has partial code in this workspace: additive tracker/material tables and migration, owner-scoped API routes, generated clients, and a dashboard-page edit. The tracker UI, full browser journey, required tests, documentation, and acceptance verification are incomplete. Treat the implementation as unfinished; do not report Phase 5 as complete.

### Phase 6 — verified in development

1. Publish a small catalog of clearly fictional sample profiles and job briefs. The samples are illustrative only and must never be sent to a live AI provider or confused with user analysis.
2. Allow only named, bounded failure/recovery scenarios on dedicated reliability runs. Do not accept arbitrary step names, failure payloads, durations, workflow types, or adapter controls from clients.
3. Persist each demo as an owner-scoped run on the existing PostgreSQL workflow queue. Use the real worker, checkpoints, attempts, events, measured timings, retry/resume/cancel paths, and existing observability.
4. Add a Reliability Lab page that makes synthetic content and adapter failures explicit, shows persisted outcomes, and links to the real live run graph.
5. Verify backend and browser scenarios, session isolation, idempotency, CSRF, abuse bounds, session deletion, and preservation of previous workflow behavior. Document only observed results.

Phase 6 is verified in development only. It does not authorize Phase 7 or publishing. Its sample data and deterministic failures remain isolated from resume-analysis runs and live provider calls.

## Phase roadmap

| Phase | Scope | Acceptance gate |
| --- | --- | --- |
| 2 — workflow engine (implemented) | Runs, steps, attempts, transitions, standalone worker, leases/fencing, checkpoints/events, retries, cancellation and restart recovery using deterministic adapters. | Passed PostgreSQL and real-subprocess verification; see Phase 2 report. |
| 3 — core processing | PDF/TXT parsing, pasted job input, allowlisted safe URL retrieval, evidence extraction, weighted scoring, real AI adapter plus labeled deterministic demo, schema validation and final persistence. | Known fixtures produce explainable normalized scores; unsupported claims are flagged; file/URL limits and provider failures are tested. |
| 4 — live execution | React Flow, SSE replay cursors, deduplication, timeline, inspector, accessible list alternative, cancellation/resume/retry and historical replay. | Actual backend state drives every node; refresh/reconnect loses no events; replay is visibly distinct from live mode. |
| 5 — productivity | Editable results, tracker CRUD, filters, actual persisted dashboard aggregates, copy and Markdown/JSON export, architecture page. | **Partial and unverified**; owner-isolated CRUD, exports and explicit Applied confirmation remain unproven. |
| 6 — reliability lab (verified in development) | Fictional public samples, isolated named adapter failures and user-visible recovery demonstrations on durable runs. | Backend and browser checks passed against the real worker and PostgreSQL; sample content and failures are labeled; no live AI or arbitrary client injection. Production behavior remains unverified. |
| 7 — quality | Security, authorization, privacy, accessibility, responsive layout and database integrity review; automated coverage. | Critical/high issues resolved; tests demonstrate ownership, SSRF boundaries and durable execution behavior. |
| 8 — publishing | Production configuration, worker startup, reviewer instructions, README, submission description, public demo. | User publishes; actual public URL, SSE, retry/recovery, persistence and isolation are verified. No success claim before verification. |

## Additional failure scenarios for later phases

- AI timeout, rate limit with Retry-After, permanent authorization/provider failure, invalid JSON and unsupported generated claims.
- Retrieval failure transitions to WAITING_FOR_INPUT without losing resume/form state.
- Worker lease expires after interruption; another owner resumes only incomplete steps.
- Browser disconnect/reconnect replays persisted events in event-ID order.
- Duplicate POST uses an owner-scoped idempotency key; final persistence has a unique run constraint.
- Cancellation during retry waits and long operations is honored where transport permits.

## Compatibility decision

Retain React/Vite/TypeScript, Python/FastAPI/Pydantic, SQLAlchemy, Alembic and PostgreSQL. The existing shared API service is a scaffold, not an implemented product; its package commands will launch FastAPI instead of introducing a second competing backend. React Router will be used for navigation as requested.

Use one public origin with `/api` routed to FastAPI and `/` to the frontend. A Reserved VM is the planned production target once the persistent worker exists. Development migrations are explicit. Replit-managed production schema changes go through Publish, not startup migration scripts. See `docs/deployment.md` for sources, constraints and open verification items.
