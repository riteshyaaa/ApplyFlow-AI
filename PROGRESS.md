# ApplyFlow AI — progress

## Current scope

**Phase 0 documented; Phase 1 retained; Phase 2 durable development engine implemented and verified. Awaiting Phase 2 review.**
Report date: 2026-12-04 (Asia/Kolkata).
**The subsequent Phase 2 brief authorized this implementation. Stop after Phase 2. Phase 3 and later remain unapproved.**

The Phase 1 sections below are historical evidence; the current Phase 2 report follows them.

## Phase 0

- Reviewed the supplied product/engineering brief through its final instruction.
- Created `PLAN.md` with MVP, phased gates and explicit acceptance criteria.
- Created architecture, database, lifecycle, API, security and deployment design documents.
- Confirmed compatibility direction from official Replit documentation: Python/FastAPI with PostgreSQL, one public origin and future Reserved VM worker.
- Decision: retain the preferred stack; reuse the empty API scaffold as the FastAPI service, not a parallel Express backend.

## Phase 1 — implemented features

- React/Vite/strict TypeScript frontend at `/`, React Router navigation, responsive/collapsible sidebar and light/dark/system theme.
- Working Overview, How it works, System status and Settings; unavailable destinations disclose their future phase.
- FastAPI at `/api`, typed Pydantic request/response models, live OpenAPI and generated TanStack Query client.
- SQLAlchemy 2 PostgreSQL persistence and versioned Alembic foundation migration.
- Random anonymous browser sessions with SHA-256 token hashes, secure HttpOnly cookies, seven-day default expiry and owner-derived access.
- Persisted workspace name/theme, CSRF-protected update/delete, deletion confirmation and fresh-session bootstrap.
- Health independent of DB; readiness checks real connectivity and required columns.
- Request IDs, structured redacted logs, no-store responses, bounded request buffering, origin protection and bounded session-creation limiting.
- Backend tests use real PostgreSQL and roll back their test rows.

## Files created or changed

| Area | Files |
| --- | --- |
| Planning | `PLAN.md`, `README.md`, `PROGRESS.md`, `replit.md` |
| Architecture | `docs/architecture.md`, `docs/api.md`, `docs/database.md`, `docs/workflow.md`, `docs/security.md`, `docs/deployment.md` |
| API | `backend/app/main.py`, `backend/run.py`, `backend/app/api/{routes,schemas}.py` |
| Core/security | `backend/app/core/{config,errors,middleware}.py`, `backend/app/services/{sessions,foundation}.py` |
| Persistence | `backend/app/database/{models,connection}.py`, `backend/alembic.ini`, `backend/migrate.py`, `backend/migrations/env.py`, `backend/migrations/versions/0001_foundation.py`, migration template and package initializers |
| Backend testing | `pytest.ini`, `backend/tests/{conftest,test_foundation,test_validation}.py` |
| Frontend | `artifacts/applyflow/src/App.tsx`, `src/index.css`, `src/pages/{overview,how-it-works,system,settings,availability,not-found}.tsx`, `src/components/af/`, session/meta hooks, navigation/error helpers and their tests, `index.html`, `package.json`, `vitest.config.ts` |
| Contract | `lib/api-spec/openapi.yaml` and regenerated `lib/api-client-react`/`lib/api-zod` outputs |
| Environment/build | `pyproject.toml`, `uv.lock`, `backend/requirements.txt`, `.env.example`, ignore files, `artifacts/api-server/package.json`, validated API service metadata, `pnpm-lock.yaml`, `scripts/post-merge.sh` |

No existing product functionality was replaced: the original Express/Drizzle files were unused starter scaffolds. The managed API service now launches Python; unused starter files are not an alternative live backend.

## Important engineering decisions

1. Retained the requested Python/FastAPI stack rather than building around the starter Express server.
2. Preserved one public origin with frontend `/` and API `/api`; no hardcoded API host or permissive CORS.
3. Used anonymous, isolated browser sessions for the foundation, **not** local passwords/JWT or a shared demo account.
4. Implemented only session/settings tables. Future run/step/event/result/application relationships are designed, not falsely claimed as migrated.
5. The architecture pipeline is static metadata, visibly labeled not executing. No fake dashboard counts, execution durations, AI output or runs.
6. Alembic is for development/source-controlled migrations. Publish owns managed production schema diffs; no deploy/startup DDL. Readiness checks schema objects instead of Alembic bookkeeping rows.
7. Reserved VM remains the planned target when the persistent worker is implemented; no worker or public deployment is claimed now.

## Commands executed and outcomes

| Command/check | Actual outcome |
| --- | --- |
| Python 3.12 and Python dependency installation through managed tooling | Succeeded |
| `pnpm --filter @workspace/api-spec run codegen` | Succeeded; generated hooks/schemas and library checks passed |
| `python -m backend.migrate` | Succeeded against development PostgreSQL |
| `python -m pytest backend/tests -q` | **42 passed** in 1.62s |
| `python -m alembic -c backend/alembic.ini check` | **No new upgrade operations detected** |
| `uv lock` | Succeeded; pinned Python project synchronized with lockfile |
| `pnpm --filter @workspace/api-server run build` | Succeeded (`uv sync --frozen` and Python compilation) |
| `pnpm run typecheck` | Passed across libraries, API syntax, frontend, mockup scaffold and scripts |
| `BASE_PATH=/ PORT=22185 pnpm --filter @workspace/applyflow run build` | Production frontend build succeeded; 1,825 modules transformed |
| `pnpm --filter @workspace/applyflow test` | **10 passed**, 2 files |
| Managed API + frontend workflow startup | Both running; clean application startup |
| `curl -fsS http://localhost:80/api/v1/health` | 200, `{"status":"ok"}` |
| `curl -fsS http://localhost:80/api/v1/ready` | 200, database connected, schema current |
| Runtime restart/persistence check through shared router | Created temporary session, saved settings, actually restarted API process, recovered the same owner/settings, deleted temporary session; passed without logging credentials |
| Development SQL schema inspection | Confirmed `af_sessions` and `alembic_version` exist |
| Desktop screenshot `/` at 1280×720 | Loaded real foundation/API/database/session states, no application console errors |
| Mobile screenshot `/settings` at 390×844 | Responsive stacked settings loaded with persisted session; no application console errors |

Backend coverage includes input/config validation, secure cookies and token hashing, persistence, independent ownership, CSRF, invalid/expired cookies, deletion, cross-origin requests, body limits, schema readiness, safe errors, rate limiting and database check constraints. Frontend tests cover navigation/phase availability and safe status/error helpers.

## Acceptance criteria status

- [x] Frontend and FastAPI start through configured routing.
- [x] Database connectivity and required schema availability verified.
- [x] Version-controlled Alembic migration applied and model/migration consistency checked.
- [x] Browser session settings persist and independent sessions are isolated.
- [x] Settings survive an actual API process restart.
- [x] Cookie security, CSRF and origin protections verified by API tests.
- [x] Validation and errors are bounded/sanitized and have request IDs.
- [x] Backend tests, frontend unit tests, typecheck and both production compilations passed.
- [x] Desktop/mobile initial renders checked.
- [x] Phase 0 documents and Phase 1 report complete.
- [x] Later phases remain disabled; no further implementation started.

## Known limitations and outstanding issues

- **No blocker found for the Phase 1 foundation.** This is not acceptance of the complete product or a production-readiness/security certification.
- Frontend tests are logic/helper unit tests, not rendered interaction or browser end-to-end coverage. Save/delete behavior was checked against the API and frontend contract, not driven through a browser.
- Snapshot checks do not prove every menu/dialog/theme interaction or every viewport. No browser end-to-end suite was run for this first build.
- Pytest emitted one upstream deprecation warning about Starlette TestClient using HTTPX. All tests passed; future dependency maintenance should address the announced migration.
- Vite emitted non-blocking source-map location warnings for the scaffold's tooltip and sheet components. Compilation completed successfully.
- Anonymous sessions have no cross-device recovery, expire, and lose access when cookies are cleared. Automatic expired-session cleanup is not implemented yet.
- Session-creation limiting is single-process and based on the observed address; it is not distributed production abuse prevention.
- Database credential metadata classification reported `not-connected` despite successful runtime migrations/readiness and direct managed SQL schema inspection. No credential was inspected or changed; actual connectivity was verified.
- The static architecture page is an initial explanation; full database relationships, operational metrics and live processing will be expanded in their corresponding phases.
- Public publishing, production schema behavior, SSE/proxy behavior, persistent worker supervision and public URL verification remain later-phase checks.

## Recommended next phase

**Phase 2 — Durable workflow engine**, only after the user reviews/approves this foundation. Build runs/steps/attempts/events, centralized legal transitions, exclusive worker claiming/leases, checkpoints, bounded retries, cancellation and restart recovery with deterministic adapters before integrating real AI.

## Not implemented

Durable worker, workflow runtime/state machine, resume uploads/parsing, job retrieval, AI provider, scoring, SSE/React Flow execution, results, tracker, reliability lab and public deployment. Planned diagrams and roadmap metadata are not evidence of execution.

---

# Phase 2 — final implementation and verification report

Report date: 2026-12-04 (Asia/Kolkata).
**Status: implemented and verified in development; STOPPED for Phase 2 review.**
The historical Phase 1 “not implemented” list above no longer describes the
durable engine. All real resume/AI/productivity/live-execution features remain
future work.

## 1. Implementation summary

- Durable PostgreSQL run creation, queue claiming, eight versioned deterministic
  development steps, checkpoints, full attempt history and ordered persistent events.
- Separate Python worker, not FastAPI BackgroundTasks or a request-lifetime task.
- Short transactions, SKIP LOCKED claiming, renewable leases, database-clock
  deadlines, unique process identity and monotonically increasing fencing generation.
- Structured async adapter contexts/results; outputs explicitly labeled
  `deterministic-development-v1`, not AI or real candidate processing.
- Bounded exponential retry with jitter, supported relative Retry-After,
  per-step timeout, manual recovery and persisted retry deadlines.
- Persistent cooperative cancellation, crash recovery from the first incomplete
  checkpoint, graceful interruption, and active-session-deletion fencing.
- Owner-scoped canonical idempotency, concurrent duplicate safety, bounded
  persistent creation quotas and safe structured REST errors.
- Frontend remains the existing shell: truthful Phase 2/API-only scope and an
  explicit destructive-session-delete warning. No new analysis/live execution UI.

## 2. Architecture decisions and trade-offs

PostgreSQL is the queue, checkpoint store and event log. It was selected over
Redis/Kafka/a distributed queue because ownership, run state, attempts, checkpoints
and events must commit together, existing PostgreSQL row locks/constraints provide
the required concurrency guarantees, and this workload does not justify another
operational dependency. This is a modular monolith, not distributed orchestration.

The API commits before returning 202. A worker independently polls due runs,
claims with FOR UPDATE SKIP LOCKED and releases the transaction before processing.
Heartbeats and every checkpoint/control update use fresh short transactions.
The lease guard checks run existence, RUNNING status, worker identity, generation,
lease deadline and cancellation under the run lock.

Checkpoint + successful attempt + step completion/event are atomic; final result
and run completion/event join the last step transaction. One final JSONB value on
one run row prevents duplicate durable final results without prematurely adding
real Phase 3 analysis tables. External side effects remain **at-least-once**:
provider execution can repeat after an uncheckpointed crash.

Default automatic budget is three total attempts per step/cycle, including
INTERRUPTED attempts. A manual retry resets only failed-step cycle counters, not
lifetime attempts or successful checkpoints. Retry waiting releases worker
ownership; absolute next-attempt timestamps remain in PostgreSQL. A Retry-After
larger than the configured cap requires explicit manual recovery rather than an
early automatic retry. Unknown/permanent/validation/configuration errors fail
without automatic retry.

## 3. Database migration and integrity

- Applied explicit development migration `0002_workflow_engine` on top of
  unchanged `0001_foundation`.
- Added `af_workflow_runs`, `af_workflow_steps`, `af_step_attempts`,
  `af_workflow_events`; all required fields, UTC timestamps and JSONB checkpoints.
- Unique owner/key, run/step-key, run/step-order, step/attempt-number and
  run/event-sequence constraints; state/counter/duration checks; queue/owner/lease
  and FK lookup indexes.
- Owner → run → step/attempt/event cascades intentionally erase the owner's
  history on session deletion. Missing runs cannot be recreated by old workers.
- Alembic consistency check: **No new upgrade operations detected**.
- No automatic runtime/build DDL, no production migration/publish performed.

## 4. API endpoints

Implemented under `/api/v1/runs`:

| Method | Path | Outcome |
| --- | --- | --- |
| POST | `/runs` | 202 after durable creation, or existing identical owner/key request; conflicting payload 409. |
| GET | `/runs` | Owner-only paginated list with optional state filter. |
| GET | `/runs/{run_id}` | Persisted snapshot and synthetic final result. |
| GET | `/runs/{run_id}/steps` | Ordered steps, summaries, checkpoints and attempt history. |
| GET | `/runs/{run_id}/history` | Ordered sequence-cursor page, next_cursor and has_more. |
| POST | `/runs/{run_id}/retry` | Explicit failed-run recovery with new bounded cycle. |
| POST | `/runs/{run_id}/resume` | Interrupted/waiting recovery, retaining completed work. |
| POST | `/runs/{run_id}/cancel` | Persistent cancel request/acknowledgement. |

The table paths are relative to `/api/v1`; `/runs` is not appended twice.
Every workflow endpoint requires a valid session. Every POST requires owner-bound
CSRF; origin/request-size protections remain. Ordinary API input cannot enable
fault injection, choose an owner/queue or submit resume/job data. Full bounded
payload/response/error details and example JSON: `docs/api.md`.

## 5. Files created and modified

| Area | Files |
| --- | --- |
| New engine | `backend/app/workflows/{definitions,states,schemas,exceptions,retries,adapters,events,repository,leases,checkpoints,store,engine,worker}.py`, package initializer |
| Persistence | `backend/app/database/workflow_models.py`, `backend/migrations/versions/0002_workflow_engine.py`, `backend/migrations/env.py` |
| HTTP/runtime | `backend/app/api/workflow_routes.py`, existing routes/main/config/middleware, `backend/app/services/foundation.py` |
| Tests | `backend/tests/test_workflow_{states,execution,api}.py`, `backend/tests/workflow_helpers.py`, two foundation expectations updated for Phase 2 metadata/route availability |
| Contract | `scripts/export_workflow_contract.py`, `lib/api-spec/workflows.generated.json`, root OpenAPI/Orval config, regenerated React Query/Zod outputs and explicit path/query export disambiguation |
| Shell copy | `artifacts/applyflow/src/pages/{overview,how-it-works,system,settings}.tsx`, `src/lib/navigation.ts`, `src/components/af/app-shell.tsx` |
| Operation | `.env.example`, managed standalone worker workflow configuration in `.replit` |
| Documentation | PLAN, PROGRESS, README, replit.md, architecture/API/database/workflow/security/deployment docs, new `docs/reliability.md` |

## 6. Actual commands and results

| Command/action | Actual result |
| --- | --- |
| Baseline `python -m pytest backend/tests -q` | **42 passed** before Phase 2 changes. |
| Baseline `pnpm --filter @workspace/applyflow test` | **10 passed** before Phase 2 changes. |
| `python -m backend.migrate` | Applied the new development schema successfully. |
| `python -m alembic -c backend/alembic.ini check` | No new upgrade operations detected. |
| Initial new-workflow-only pytest pass | **59 passed**, before additional quota/edge-case tests were added. |
| Final `python -m pytest backend/tests -q --tb=short` | **105 passed**, one upstream Starlette/httpx deprecation warning, 30.67 s. |
| `python -m compileall -q backend/app` | Passed. |
| `python -m scripts.export_workflow_contract` | Generated only transitive workflow contract dependencies. |
| `pnpm --filter @workspace/api-spec run codegen` | Passed; generated client and Zod schemas; library typecheck passed. |
| `pnpm run typecheck` | Passed all workspace libraries/artifacts/scripts, including Python syntax check. |
| `pnpm --filter @workspace/applyflow test` | **10 passed**, two test files. |
| `PORT=5173 BASE_PATH=/ pnpm --filter @workspace/applyflow build` | Passed; non-blocking pre-existing tooltip/sheet sourcemap warnings. This supplies build-only configuration; it does not change managed service ports. |
| `pnpm --filter @workspace/api-server build` | Frozen Python dependency sync + Python compilation passed. |
| Restart existing managed API/frontend services | Both serving successfully after restart. |
| Start `ApplyFlow durable worker` workflow | Standalone default-queue Python worker running. |
| HTTPS runtime HTTP smoke through development proxy | Health/readiness/docs 200; POST 202; managed worker COMPLETED, eight checkpoints, 20 ordered events, duplicate key replay returned same ID; own test session cleanup 200. |
| Desktop preview screenshot | Loaded without browser errors; correct Phase 2 synthetic/API-only labels and healthy connections. |
| Mobile `/settings` full-page screenshot | Loaded at 402 px without browser errors; deletion warning explicitly includes runs, checkpoints and history. Dialog/button interactions were not browser-driven. |
| Managed workflow log review | API/frontend/worker running; committed step events and final completion logged, no worker-cycle or request failures observed. |
| `git diff --check` | Passed. |

The initial codegen attempt rejected local external references and cleaned old
outputs. Fixed by narrowly allowlisting the local fragment, then resolving the
generator's path-schema/query-type export collision; regeneration and typechecks
passed. The first shell frontend build lacked managed PORT/BASE_PATH and failed
explicitly; rerunning with build-only values passed. Neither issue was hidden or
treated as success.

## 7–8. Existing and new tests

- Original **42 backend tests retained and passing**. Two assertions intentionally
  changed: foundation reports Phase 2 enabled development engine; runtime OpenAPI
  now includes runs while SSE stays absent. Security/persistence coverage was not removed.
- **63 new backend tests passed**, for a final total of 105.
- Existing **10 frontend logic/helper tests passed**. No rendered form/browser
  interaction coverage or full browser end-to-end run is claimed.
- Real PostgreSQL, committed isolated test owners/queues, cascading cleanup,
  actual subprocesses, barriers and bounded database-condition polling were used.
  No truncation of shared tables, SQLite substitution or fixed-delay completion guessing.

## 9. Mandatory reliability scenarios

| Scenario | Status | Executed evidence |
| --- | --- | --- |
| A — successful workflow | **PASS** | Eight SUCCEEDED steps/checkpoints, dependency outputs from persisted predecessors, ordered events, actual durations and one final result. |
| B — transient failure/retry | **PASS** | Temporary timeout/rate limit: persisted next-attempt time, retry event metadata, later success; completed steps remain at attempt 1. Separate real-worker restart preserved retry/checkpoints. |
| C — permanent failure | **PASS** | Failed once without auto retry; five earlier checkpoints preserved, downstream skipped. |
| D — worker crash/recovery | **PASS** | Killed actual CLI worker with SIGKILL during fourth step, waited for real lease expiry/recovery, launched replacement; first three complete step/attempt/checkpoint snapshots unchanged. |
| E — concurrent workers/fencing | **PASS** | Two actual worker processes yielded one attempt per step and one final completion; barrier claim race allowed one owner; stale generation heartbeat/checkpoint rejected after takeover. |
| F — duplicate requests | **PASS** | Concurrent actual POST handlers and repository inserts returned one run/eight steps; mismatched reuse 409; cross-owner same keys independent. |
| G — cancellation | **PASS** | Active CLI worker acknowledged persistent cancel, preserved completed checkpoints, never started remaining steps, no final result. Queued/retry/interrupted cases also passed. |
| H — transaction failure | **PASS** | Raised after SQL flush before checkpoint commit; checkpoint/success/event rolled back together, then recovery continued safely. Automatic checkpoint retry also passed. |

Additional passing edge cases: full transition matrices, manual new retry cycles,
graceful SIGTERM interruption, exhausted interrupted-attempt budget, invalid output,
actual step timeout, unsupported persisted definition, long Retry-After policy,
database uniqueness and session deletion fencing. See `docs/reliability.md`.

## 10. Security verification

- All workflow reads and mutations enforce valid cookie-derived session ownership.
- Cross-owner detail/steps/history/retry/resume/cancel tests returned 404; same
  fixed handler handles absent IDs.
- Missing session 401, missing mutation CSRF 403, state conflicts 409 and invalid
  public fault controls/pagination 422 verified.
- Concurrent idempotency, owner-scoped keys and persistent creation quota 429
  verified; idempotent replay still works at quota.
- Active-session deletion cascaded data; late checkpoint and recovery could not
  resurrect it. UI confirmation now explains workflow/history deletion.
- Event payload tests excluded cookie/CSRF/token hash/raw fixture/key data.
- Internal Python injection requires both explicit test environment and test flag;
  public schemas reject injection/owner/documents/arbitrary workflows.
- No paid provider, remote URL retrieval, upload or new credential integration.
- This is focused Phase 2 verification, **not a full production security audit**.

## 11. Acceptance checklist

- [x] Existing Phase 1 functionality/tests retained.
- [x] All eight deterministic steps execute and persist state.
- [x] Checkpoints survive actual worker termination.
- [x] Crash recovery and retry scheduling survive real process restart.
- [x] Concurrent claiming, fencing and final result uniqueness verified.
- [x] Concurrent owner-scoped idempotency verified.
- [x] Persistent queued/running/retry/interrupted cancellation verified.
- [x] Real backend timestamps, attempt durations and ordered history persisted.
- [x] Session isolation, CSRF, deletion safety and bounded input verified.
- [x] Migration consistency, new tests, frontend/backend builds and typechecks passed.
- [x] Documentation updated to distinguish implemented and future behavior.
- [x] No Phase 3 processing, SSE, tracker, public lab or publish performed.

## 12–14. Limitations, risks and Replit compatibility

- Only synthetic fixtures execute. A successful run is not resume parsing,
  compatibility analysis or AI output.
- There is no live graph/history UI yet; use the REST API and `/api/docs`.
- Async adapters must use bounded nonblocking I/O. Cooperative cancellation does
  not guarantee a remote external operation stops. Exactly-once external work
  is not claimed; future adapters need provider idempotency/side-effect design.
- Repeated interrupted attempts exhaust the same budget and require manual retry.
  There is no separate administrator queue UI/dead-letter service.
- Anonymous sessions expire and cannot recover lost cookies; expired-owner
  cleanup and personal-data retention automation remain unimplemented.
- Default owner quotas are development safeguards, not complete production
  multi-instance/per-IP abuse controls. Real private data/provider budgets need
  further authentication/security work.
- PostgreSQL pool/claim performance and failure behavior under large production
  load or prolonged database/network outage have not been load-tested.
- Development managed worker is running and processed a real default-queue
  request. Official Replit docs confirm Reserved VM as appropriate always-on
  background-worker compute; Autoscale can scale to zero. Development workflows
  do **not** establish production supervision.
- No production publish/URL, real deployment restart/supervision, production
  schema transition, proxy SSE or external-provider behavior was verified.
- Upstream deprecation and non-blocking scaffold sourcemap warnings remain.
- No blocker found for the scoped Phase 2 development engine.

## 15. Recommended Phase 3 plan — proposal only

After separate user review/approval:

1. Define typed resume/job/evidence/material/result schemas and privacy/retention
   boundaries; add corresponding versioned migrations without changing run durability.
2. Implement bounded PDF/TXT extraction with temporary-file cleanup and evidence
   references; support pasted job text first.
3. Add allowlisted job-source retrieval with redirect/address/SSRF controls and an
   explicit pasted-input fallback; do not introduce arbitrary URL fetching.
4. Replace marker processing with real structured adapters, deterministic
   evidence-based compatibility logic and labeled sample fixtures; connect a
   supported AI integration only when required, with budgets and timeouts.
5. Validate output/evidence, flag unsupported generated claims, persist real
   results atomically and retain provider idempotency safeguards.
6. Verify scoring fixtures, parsing bounds, owner isolation, provider failures and
   checkpoint compatibility, then stop for review again. Leave live SSE/React
   Flow and tracker to their separate approved phases.

**No Phase 3 work has started.**
