# Architecture — ApplyFlow AI

## Current foundation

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
                                           └── owner-isolated sessions/preferences
```

The Phase 1 frontend is a real application shell connected to the real API and database. The architecture diagram is **static documentation**, not an executing workflow. Future feature pages are honest availability notices, not fake runs.

## Planned modular monolith

One API codebase separates transport, configuration, database models/repositories, processing services and orchestration. A PostgreSQL-backed worker will run alongside the API on an always-on deployment. No Redis, Kafka, distributed microservices or external queue is needed for this scope.

```text
POST /runs → transactional run + pending steps → immediate run ID
                                                  │
                   PostgreSQL queue ← leased worker claims
                                                  │
 Validate → Parse → Retrieve → Extract → Match → Generate → Validate → Persist
                                                  │
                   checkpoint + ordered event in one transaction
                                                  │
             PostgreSQL event log → SSE with cursor replay → React Flow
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
6. **No workflow features in Phase 1:** build and verify the foundation before introducing workers, AI calls or realistic-looking demo execution.

Related: [database design](database.md), [API contracts](api.md), [workflow lifecycle](workflow.md), [security](security.md), [deployment](deployment.md).
