# Architecture — ApplyFlow AI

## Current implementation — Phase 2

```text
Browser — React + TypeScript + Vite
   │ same-origin typed JSON requests, HttpOnly session cookie
   ▼
Shared path router
   ├── /       → Vite frontend (production: built static files)
   └── /api/*  → Python FastAPI
                    ├── typed request/response schemas
                    ├── safe request IDs and structured logs
                    ├── anonymous-session ownership + CSRF
                    └── SQLAlchemy 2 → PostgreSQL
                                           ├── owner-isolated sessions/preferences
                                           ├── runs / steps / attempts / ordered events
                                           └── synthetic final result on the run row
                                                ▲
                           Standalone Python worker (no HTTP request lifetime)
                              short transactions / SKIP LOCKED / fenced leases
```

The frontend remains a real application shell connected to the API/database. Phase 2 adds **API-only deterministic development execution**, not AI or resume analysis. The frontend architecture diagram remains **static documentation**, not live execution. Future feature pages are availability notices, not fake runs.

## Modular monolith and process boundaries

One codebase separates transport, configuration, database models/repositories, processing adapters and orchestration. A standalone PostgreSQL-backed worker runs separately from FastAPI in development. An always-on production worker remains a deployment requirement, not a verified deployment. No Redis, Kafka, distributed microservices or external queue is needed.

```text
POST /runs → transactional run + pending steps → immediate run ID
                                                  │
                   PostgreSQL queue ← leased worker claims
                                                  │
 Validate → Parse → Retrieve → Extract → Match → Generate → Validate → Persist
                                                  │
                   checkpoint + ordered event in one transaction
                                                  │
             PostgreSQL event log → paginated REST history (implemented)
                                  → SSE / React Flow (future Phase 4 only)
```

Each service returns typed values and sanitized domain errors. The orchestration layer alone advances states, schedules retries and controls leases. Frontend timers must never synthesize processing state or duration.

## Responsibilities and boundaries

- **Frontend:** owner-scoped data display, form validation, live graph/list, event deduplication, reconnection reconciliation and accessible recovery controls.
- **API:** validation, ownership authorization, rate limits, request IDs and transactions; never execute an entire analysis inside a request.
- **Worker (Phase 2):** claim queued work, heartbeat leases, execute steps, checkpoint outcomes and preserve retry timing.
- **Resume service (Phase 3):** temporary bounded PDF/TXT extraction with evidence; no original files retained by default.
- **Job retrieval (Phase 3):** explicit supported-domain adapters with redirect/address checks; pasted-text fallback rather than unsafe arbitrary fetching.
- **Matching (Phase 3):** deterministic, evidence-based scoring with 50/20/20/10 category weights normalized over explicit applicable requirements. This is not hiring probability or an employer ATS score.
- **AI adapter (Phase 3):** provider-independent validated outputs, timeouts and input limits; no tool access to secrets, database or filesystem. A deterministic demo provider is always labeled.
- **Persistence:** constraints, indexes, ownership and transaction boundaries enforced in PostgreSQL, not just browser state.

## Engineering trade-offs

1. **Modular monolith over microservices:** fewer operational dependencies and easier transactional state/event consistency for a small application.
2. **Anonymous sessions in the foundation:** frictionless public access with real ownership boundaries; cookies are not cross-device accounts. Supported account auth will be evaluated before personal resume use. There is no local password/JWT implementation.
3. **At-least-once execution:** a worker can crash after an external provider responds but before a checkpoint commits. Idempotent local writes and provider idempotency help; exactly-once external execution is not promised.
4. **Durable events rather than memory-only pub/sub:** allows reconnect/replay and process restart. Ordered IDs are cursors, not a claim of global wall-clock ordering.
5. **FastAPI plus generated TS client:** runtime API schemas and the versioned frontend contract must stay aligned; codegen is rerun after contract changes.
6. **Phase separation:** the approved Phase 2 engine executes eight synthetic markers through a replaceable async adapter. The core does not parse resumes, fetch URLs, call AI or implement a public failure lab.
7. **Short transactions:** creation, claim, heartbeat, start, checkpoint, failure scheduling and control operations each open a fresh transaction. No transaction spans adapter execution, backoff waiting or process polling.
8. **Fencing:** every worker mutation locks the run and checks worker ID, monotonically increasing generation, RUNNING status, unexpired database-clock lease and persistent cancellation flag. Deletion and terminal states cannot be undone by an old worker.
9. **Atomic observability:** checkpoint, attempt outcome, step status and ordered event commit together; final result and run completion join the last checkpoint transaction. Structured worker event logs are emitted only after commit.

Related: [database design](database.md), [API contracts](api.md), [workflow lifecycle](workflow.md), [security](security.md), [deployment](deployment.md).
