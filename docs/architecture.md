# Architecture — ApplyFlow AI

## Current implementation — Phase 6 (Phase 5 remains partial)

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
                    ├── same-origin SSE (read-only persisted-event projection)
                    └── SQLAlchemy 2 → PostgreSQL
                                           ├── owner-isolated sessions/preferences
                                           ├── runs / steps / attempts / ordered events
                                           ├── durable resumes / jobs / evidence
                                           └── real results / selected materials / provider usage
                                                ▲
                           Standalone Python worker (no HTTP request lifetime)
                              short transactions / SKIP LOCKED / fenced leases
```

The frontend supports resume submission, durable evidence-backed results, consistent run snapshots, SSE observation with polling fallback, an execution graph, client-only replay, and the Phase 6 Reliability Lab. The Lab uses fixed fictional samples and server-defined deterministic failure scenarios on the existing persistent worker; it does not invoke live AI. Phase 5 tracker/dashboard work remains partial and unverified. This architecture diagram is **static system documentation**, not a particular run's execution graph. See [processing.md](processing.md) for evidence, provider, storage and scoring decisions and [observability.md](observability.md) for the snapshot/SSE protocol.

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
              PostgreSQL event log → paginated REST history
                                   → bounded SSE / React Flow observer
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
6. **Phase separation:** the core orchestrates and fences; versioned adapters perform synthetic development steps, isolated Reliability Lab scenarios or real analysis. The core itself does not contain provider/scoring/document logic. Private live observation is implemented over the durable event log; Lab failures are fixed server-side and never control real provider calls.
7. **Short transactions:** creation, claim, heartbeat, start, checkpoint, failure scheduling and control operations each open a fresh transaction. No transaction spans adapter execution, backoff waiting or process polling.
8. **Fencing:** every worker mutation locks the run and checks worker ID, monotonically increasing generation, RUNNING status, unexpired database-clock lease and persistent cancellation flag. Deletion and terminal states cannot be undone by an old worker.
9. **Atomic observability:** checkpoint, attempt outcome, step status and ordered event commit together; final result and run completion join the last checkpoint transaction. Structured worker event logs are emitted only after commit.

Related: [database design](database.md), [API contracts](api.md), [workflow lifecycle](workflow.md), [security](security.md), [deployment](deployment.md).
