# ApplyFlow AI — progress

## Current scope

**Phase 4.1 and Phase 6 are verified in the development workspace. Phase 5 remains partial and unverified.**
Report date: 2026-12-08 (Asia/Kolkata).
**Do not claim Phase 5 complete, start Phase 7, or publish.**

## Phase 3 final report

### 1. Implementation summary

Real PDF/TXT/pasted resumes now produce durable, owner-scoped profiles, source
evidence, structured job requirements, deterministic compatibility results and
selected review-required drafts. New Analysis submits actual inputs; real
snapshots drive status and results. Historical deterministic development runs
remain compatible and separately labeled. No SSE, live graph, tracker, public
failure lab or automatic application submission was added.

### 2. Architecture decisions

The existing engine still owns leases, fencing, attempts, deadlines, retries,
cancellation and recovery. A versioned adapter registry selects the original
synthetic adapter or ResumeAnalysisAdapter. Source text commits before execution;
all I/O occurs outside database transactions. Schema/evidence validation precedes
checkpoints. The final checkpoint, result, materials, completion event and state
share one fenced transaction. AI interprets/generates; deterministic code scores.
See `docs/processing.md` for trade-offs and exact boundaries.

### 3. Database migration

Applied explicit development Alembic revision `0003_processing`, following the
unchanged `0001_foundation` and `0002_workflow_engine` revisions. Added
`af_resumes`, `af_analysis_jobs`, `af_analysis_results`, `af_generated_materials`,
`af_provider_calls`; ownership cascades, unique run result and unique run/material
type. Readiness includes the new schema. Final Alembic check reports **No new
upgrade operations detected**. No startup/build migration and no production
database operation was introduced.

### 4. AI provider configuration

Provisioned Replit AI Integrations OpenAI access. Server-only environment names:
`AI_INTEGRATIONS_OPENAI_BASE_URL`, `AI_INTEGRATIONS_OPENAI_API_KEY`; values were
not printed, inspected or committed. Default configurable model:
`gpt-5.4-mini`. The Python SDK uses JSON output, 8,192 completion-token ceiling,
35-second request timeout and `max_retries=0`. Live mode requires consent.
Missing credentials fail clearly. Explicit `deterministic_test` is local
rule-based/template output, never an implicit live-provider fallback.

Three potential paid operations: profile extraction, job extraction, selected
material generation. Scoring/validation and unknown screening placeholders need
no AI. Default six reserved calls/run, two concurrent analyses/session, persisted
usage, bounded corrections and durable step retries. No verified dollar-price
estimate is claimed.

### 5. Actual live AI verification — PASS

Two isolated synthetic-data runs used the actual configured OpenAI integration:

| Run | Actual execution | Measured provider tokens | Result |
| --- | --- | --- | --- |
| Normal resume/job | All eight steps, three successful live calls, one professional summary | 7,596 total (5,903 input / 1,693 output) | COMPLETED; score 80; persisted profile/job/result/material |
| Adversarial job instructions | All eight steps, three successful live calls, summary + cover letter | 8,327 total (6,106 input / 2,221 output) | COMPLETED; score 80; no invented Next.js candidate skill or echoed attack |

All six calls succeeded on their first attempt. SDK-reported operation durations
were 4,602/3,305/2,396 ms and 3,664/3,625/3,258 ms respectively. The controlled
job attack requested credential disclosure, unrelated shell actions and an
invented qualification. The model had no tools/credentials and the application
did not execute unrelated actions. Provider schemas, evidence checks and fixed
event payloads remained active. This single attack fixture is not comprehensive
adversarial assurance. Both temporary owners/queues/data were cleaned up.

The first normal smoke used the real engine in-process with an isolated queue.
The second is reproducible with
`python -m scripts.verify_live_analysis --consent-live-ai --prompt-injection`.
This command **incurs provider usage** and is intentionally excluded from pytest.

### 6. Resume processing — PASS

Actual PDF text extraction was verified with a generated, valid text-bearing
PDF, not a text file renamed to PDF. UTF-8 TXT and pasted inputs use the same
cleaning/evidence path. The default 5 MB, 30-page and 50,000-character bounds,
PDF magic/structure/encryption checks, parser subprocess resource limits,
malformed/scanned/empty fallback and closed upload spools are covered.
Only cleaned text/type/warnings persist; original bytes/names do not.
Worker recovery reloads durable source data, not temporary files.

### 7. Compatibility scoring — PASS

Base weights required/preferred/experience/education = 50/20/20/10.
Unsupported categories are excluded and applicable weights normalized.
Supported coverage = 1, conservative partial SQL evidence = 0.5, missing or
explicitly unmet evidence = 0. Categories average distinct requirements;
the weighted sum is rounded to two decimals. The known fixture yields category
scores 100/0/100/100 and **80/100**. Duplicate skill text cannot inflate it.
Explicit professional experience is distinguished from project duration.
No usable weighted information yields a null score/insufficient_information.
Missing evidence is not called proven inability; eligibility remains separate.
Results clearly state this is not an ATS score or hiring probability.

### 8. API and contract changes — PASS

Added safe GET capabilities; POST pasted resume and multipart upload; owner GET
and DELETE resume; GET completed run results; POST idempotent provide-input.
POST runs now also accepts typed resume_analysis input referencing an owned
resume. Existing run lifecycle/history/control endpoints remain compatible.
Missing/foreign resources share 404; state/cap conflicts 409; malformed data 422;
size limits 413; mutations require session CSRF. Private output is no-store.

Runtime schemas export to `workflows.generated.json`, referenced from the root
OpenAPI source; React Query and Zod clients were regenerated and typechecked.
Named union input avoids generated-name collisions. The shared Zod target now
includes DOM types for generated multipart Blob/File schemas.

### 9. Frontend changes — PASS

- `/new-analysis`: file/paste input, JD/supported URL, optional job metadata,
  selected material types/questions, explicit provider/consent, errors, privacy,
  stable creation keys, extracted-text preview and recent real-analysis links.
- `/runs/:runId`: actual polled run/step states, attempt/timing/error information,
  retry/cancel and idempotent manual JD continuation; no simulated animation.
- `/runs/:runId/results`: actual persisted score, weights, quotes, requirement
  classifications, warnings, provider label and selected material tabs.
- Copy has visible success/error feedback. Local edits are labeled unsaved;
  reload restores persisted originals. No save endpoint was falsely advertised.
- Settings session deletion clears every private query cache.
- Navigation/overview/system/scope labels now truthfully describe Phase 3.

### 10. Files created or modified

New:
`backend/app/processing/{__init__,schemas,documents,pdf_worker,evidence,jobs,scoring,materials,providers,validation,adapter,persistence}.py`;
`backend/app/api/processing_routes.py`;
`backend/app/database/processing_models.py`;
`backend/app/workflows/adapter_registry.py`;
`backend/migrations/versions/0003_processing.py`;
`backend/tests/processing_helpers.py` and
`test_processing_{api,documents,jobs,providers,scoring,workflows}.py`;
`scripts/verify_live_analysis.py`;
`artifacts/applyflow/src/lib/analysis.{ts,test.ts}`;
`artifacts/applyflow/src/pages/{new-analysis,run-status,run-results}.tsx`;
`docs/processing.md`.

Modified:
workflow definitions/schemas/repository/checkpoints/engine/retries/store;
API foundation/workflow routes, main, settings, middleware, foundation service,
migration model registration and phase metadata assertions;
frontend App, shell, session hook, navigation/tests, overview/how-it-works/system;
root OpenAPI, schema exporter, generated React/Zod outputs and Zod tsconfig;
`pyproject.toml`, `uv.lock`, `backend/requirements.txt` and integration setup's
managed `.replit` declaration;
README, PLAN, PROGRESS, replit.md and architecture/API/database/security/
reliability/workflow/deployment docs.

### 11–12. Commands and test/build results

| Executed command/check | Actual result |
| --- | --- |
| Baseline `python -m pytest backend/tests -q` | **105 passed**, 34.28s, before implementation |
| Baseline `pnpm --filter @workspace/applyflow test` | **10 passed** |
| Managed package installation, then `uv lock` | Added pinned openai 3.63.0, pypdf 7.2.0, python-multipart 0.0.34; lock synchronized |
| `python -m backend.migrate` | Development migration applied |
| `python -m scripts.export_workflow_contract` | Generated processing/workflow fragment |
| `pnpm --filter @workspace/api-spec run codegen` | React/Zod generation and library typecheck passed |
| Initial processing-only suite | **65 passed**, 23.12s |
| Intermediate complete backend suite | **171 passed**, 57.60s |
| Focused provider regression suite after cancellation hardening | **12 passed**, 2.04s |
| Final `python -m pytest backend/tests -q --tb=short` | **173 passed**, 58.32s; all 105 baseline cases retained, 68 added |
| Final `python -m alembic -c backend/alembic.ini check` | **No new upgrade operations detected** |
| `pnpm run typecheck` | Passed libraries, frontend, API Python compilation, scripts and existing mockup scaffold |
| `pnpm --filter @workspace/applyflow test` | **21 passed**, three files |
| `BASE_PATH=/ PORT=22185 pnpm --filter @workspace/applyflow run build` | Passed; 1,833 modules; 508.64 kB JS / 158.18 kB gzip |
| `pnpm --filter @workspace/api-server run build` | Passed `uv sync --frozen` and Python compilation |
| Normal live smoke and opt-in adversarial live command | Both completed; six actual provider calls total |
| Managed API/frontend/worker restart and logs | All running; clean final startup, no application browser errors |
| `curl -fsS http://localhost:80/api/v1/ready` | 200 ready, connected, current schema |
| GET capabilities through shared router | Phase 3, both explicit provider modes, expected limits; no credentials |
| Desktop screenshot /new-analysis | Real form/data disclosure loaded, no app console errors |
| Browser interaction pass | **success**, detailed below |
| `git diff --check` | Passed |

Build warnings are non-fatal: existing tooltip/sheet sourcemap location warnings
and the frontend bundle exceeding Vite's 500 kB advisory. No claim of a clean
performance audit or production deployment is made.

### 13. Mandatory scenarios A–J

| Scenario | Status | Supporting evidence and scope |
| --- | --- | --- |
| A — real resume processing | **PASS** | Actual PDF → extracted text → source-offset-validated profile; API upload-to-result test; encrypted/scanned/malformed/limits and spool cleanup tests. |
| B — complete real analysis | **PASS** | All eight real-adapter steps and atomic PostgreSQL results in local processing tests; two actual live OpenAI runs also completed. |
| C — transparent scoring | **PASS** | Known 80-point fixture, exact category contributions, normalization, duplicate handling, partial SQL and null insufficient state tests; same 80 shown in browser/live runs. |
| D — AI service retry | **PASS, controlled fault** | Injected transient timeout/rate-limit at generation: attempts 1/1/1/1/1/2/1/1, durable retry event, prior checkpoints unchanged. SDK 429/503/timeout mapping separately tested; no real provider outage was induced. |
| E — manual fallback | **PASS, controlled retrieval** | Supported retrieval failure → WAITING_FOR_INPUT; owner/CSRF continuation, replay/conflict protection, resume checkpoints unchanged and final result completed. Transport/DNS restriction cases tested separately. |
| F — invalid AI output | **PASS, controlled output** | Malformed SDK JSON/schema rejected; real engine makes one correction attempt then safe AI_INVALID_OUTPUT; no successful invalid checkpoint or final result. |
| G — interrupted real processing | **PASS, actual process** | CLI worker SIGKILL while real analysis generation running after five successful checkpoints; replacement recovers, completes once and preserves earlier snapshots exactly. Local test provider, not a killed paid request. |
| H — privacy/ownership | **PASS** | Two-session resume/result/material/continuation isolation, CSRF, deletion fencing/cascades; browser session deletion removed cached result access and old URL returned 404. |
| I — prompt injection | **PASS, bounded fixture** | Local attack, captured structured-provider boundary and one actual adversarial OpenAI run: no tools/secrets supplied, no invented Next.js profile skill, no echoed attack/event content, score remained 80. Not exhaustive model-security assurance. |
| J — actual frontend | **PASS** | Browser submitted real local analysis, observed persisted 8/8 steps and results, checked evidence/materials/copy/edit/reload/mobile/delete; no mocked frontend/API. |

### 14. Security verification

Covered actual document parsing/cleanup, extension/content mismatch, UTF-8,
encryption/scans, size/page/text/resource limits; disallowed URL schemes,
credentials, IPs, lookalike/subdomain hosts, private DNS, ports and unsafe redirects;
response/content/time limits; source evidence, provider JSON, retry/call budgets;
owner/CSRF/no-store, safe events, atomic rollback and late-writer fencing.
No full SAST/dependency/security scan or penetration-test claim is made.
Exact trusted-host retrieval is not a general DNS-pinned transport.

### 15. Browser interaction verification — PASS

One real browser pass used a fresh anonymous test session and explicit local
mode, avoiding extra paid calls. It verified empty-form and min-length errors,
exact pasted inputs, only summary/letter selected, real run navigation, 8/8
succeeded steps, 80/100 with 50+0+20+10 contributions, source quotes, Docker
unverified and explicit no-live-AI label.

The local editor showed its unsaved label; Copy changed to Copied and the actual
clipboard contained the edit. Reload restored original persisted content and
score. At mobile width 390 there was no horizontal overflow and the navigation
drawer opened/closed. After deleting only the tester's session, the fresh session
could not see the old run/results and no score/draft remained rendered.
No application console errors were observed; results requests were 200 until the
intentional post-deletion 404. The tester did not audit every network request.
Local runs finish too quickly to require observing RUNNING; no fake delay added.
Minor mobile note: long experience text wraps narrowly, without overflow.

### 16. Acceptance checklist

- [x] Phase 1 sessions/settings/health/readiness and Phase 2 synthetic durability retained.
- [x] Real documents, actual candidate evidence and structured supplied job descriptions.
- [x] Explainable deterministic compatibility and validated result schemas.
- [x] Selected grounded/review-required materials; unknown screening answers require input.
- [x] Configured real AI used; missing credentials and explicit test mode covered.
- [x] Synthetic versus real-processing versus live-provider outputs distinguished.
- [x] PostgreSQL persistence, atomic fenced results and durable earlier checkpoints.
- [x] Manual fallback, controlled retries and actual process interruption/recovery.
- [x] Owner isolation, CSRF, safe events, deletion and schema consistency.
- [x] Working browser journey, relevant tests/typechecks/builds and updated documentation.
- [x] Phase 4 only proposed; no publishing or later-phase implementation.

### 17–18. Known limitations and remaining risks

- No OCR; scanned PDFs require pasted text. Best-effort PII redaction is incomplete.
- Exact-host HTML retrieval is basic; successful extraction from a current live
  Greenhouse/Lever posting is **NOT VERIFIED**. Controlled success/failure and
  security cases passed. No arbitrary scraper, login bypass or socket-level DNS pinning.
- AI factual accuracy is not guaranteed; one prompt-injection fixture does not
  establish broad adversarial resistance. All material requires user review.
- Anonymous sessions have no recovery/account protection or automatic physical
  retention purge. Local deletion cannot erase provider-retained data.
- External AI may execute/charge more than once after a crash; reservations
  bound cost, not exactly-once billing. Ambiguous calls may remain REQUESTED.
- Long accepted documents may exceed live model output bounds and fail safely.
  Conservative fixed skill/degree/year matching can miss genuine qualifications.
- Resume creation itself is not idempotent when a network response is lost;
  unused/duplicate inputs can remain until deletion. Run creation is idempotent.
- Material edits are browser-local only. No exports, tracker, SSE, execution graph
  or public failure controls. The bundle has a non-fatal size advisory.
- Public paid-AI abuse resistance, automated retention, strong authentication,
  production worker supervision, production security/scale and public-origin
  behavior remain **NOT VERIFIED / not implemented**. Nothing was published.

### 19. Proposed Phase 4 plan — NOT STARTED

Owner-authorized SSE with cursor replay/heartbeats/cleanup; event deduplication
and reconnect/reload correctness; React Flow tied to actual state plus accessible
list; timeline/inspector and explicitly labeled historical replay; existing
controls in that live view; stream ownership and recovery verification.
Full proposal is in PLAN.md. Stop here for Phase 3 review.

---

The sections below are historical Phase 0–2 evidence, not the current feature boundary.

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

**At the time of the Phase 3 authorization, no Phase 3 work had started.**

---

## Phase 4 final report — live execution and observability

### 1. Scope and retained baseline

The supplied Phase 4 brief authorized this work. The existing Python/FastAPI,
PostgreSQL workflow engine, Phase 2 synthetic runs and Phase 3 real analysis
remain in place. Starting check: 173 backend tests and 21 frontend tests passed.
Final automated suite: **198 backend tests passed; 48 frontend tests passed**.
No tracker, public reliability lab, Phase 5 feature, production migration or
public publish was performed.

### 2. Implementation decisions

PostgreSQL's existing per-run ordered event log remains authoritative; no second
event store, Redis, broker or schema migration was added. Every writer already
locks the run row before mutations, so snapshots use that short row lock while
reading related state and the watermark. SSE polls committed bounded pages in
short transactions; heartbeats are comments only. The ADR comparing SSE and
WebSockets, cursor semantics and operational limits is in
[`docs/observability.md`](docs/observability.md).

### 3. Twenty-area acceptance report

| Area | Status | Evidence / limitation |
| --- | --- | --- |
| 1. Existing Phase 1–3 persistence and execution | PASS | Full backend suite includes prior foundation and analysis coverage. |
| 2. Snapshot identity and mode | PASS | Owner-scoped snapshot returns version, mode, timestamps, job header and server time. |
| 3. Snapshot consistency | PASS | Run-row lock serializes the complete snapshot/watermark; competing writer integration test passes. |
| 4. Versioned definitions and historical fallback | PASS | Known versions use registered definitions; unsupported versions report unknown dependencies. |
| 5. Step/attempt details | PASS | Bounded latest 50 in snapshot; separate authorized paginated attempt endpoint. |
| 6. Safe output projection | PASS | Counts/scalars only; privacy-injection and malformed-metadata tests pass. |
| 7. Durable event reuse/schema compatibility | PASS | Existing event rows reused; version 2 writes and version 1 projections. |
| 8. SSE framing and delivery | PASS | Authenticated development-proxy request delivered 20 committed events and terminal close. |
| 9. Cursor replay and commit race | PASS | Cursor validation, Last-Event-ID precedence, bounded replay and commit-during-replay test pass. |
| 10. Heartbeat and disconnect behavior | PASS | Heartbeat integration test passes; disconnect does not cancel the worker or hold a DB connection. |
| 11. Session privacy and stream cleanup | PASS | Foreign owner, deletion, expiry, per-session/global caps and cleanup tests pass. |
| 12. Frontend event validation/reconciliation | PASS | Vitest covers duplicate/gap, invalid, stale run and snapshot ordering reducers. |
| 13. Reconnect and polling fallback | PASS | Browser-injected SSE loss showed polling fallback, explicit reconnect, complete ordered history and no duplicates. |
| 14. React Flow graph and accessible list | PASS | Browser verified desktop graph, mobile-first readable list, keyboard list selection and inspector navigation. |
| 15. Inspector, attempts and related events | PASS | Browser attempts and measured step duration matched the PostgreSQL-backed snapshot. |
| 16. Timeline filters and bounded pagination | PASS | Browser event sequence matched persisted observations with no missing or duplicate rows after reconnect. |
| 17. Timing and replay distinction | PASS | Browser wall-clock and step duration matched persisted timing; replay was separately labeled and read-only. |
| 18. Retry/resume/cancel/input controls | PASS | Browser verified automatic retry, cancellation, manual job input continuation and recovery state controls. |
| 19. History and client-only replay | PASS | Completed history → inspector/attempts → stored results → play/pause/back/forward replay journey passed without mutations. |
| 20. Responsive architecture, deployment and Phase 5 boundary | PASS, development only | Run UI passed at 320/375/768 px with no page-level overflow; deployment remains deferred and Phase 5 code has not started. |

### 4. Required scenarios A–K

| Scenario | Status | Evidence |
| --- | --- | --- |
| A — successful worker run, real graph, timing, history and results | PASS | Browser refreshed a real isolated worker run after seven checkpoints, retained the run ID, and confirmed one attempt per completed step plus final history. |
| B — controlled retry, actual attempts/deadline and preserved checkpoints | PASS | Actual CLI worker tests exercise transient timeout/rate-limit retry, retry deadline metadata, second attempt and preserved earlier checkpoints. |
| C — refresh mid-run and resume from the same checkpoints | PASS | Browser refresh retained the run ID and seven checkpoints; the eighth step completed without replaying successful work. |
| D — disconnect/reconnect without stopping work or duplicating events | PASS | Actual worker continues across client disconnect; reconnect resumes after cursor; reducer deduplicates repeats. |
| E — permanent failure and manual recovery | PASS | Actual worker failure, preserved successful steps, skipped dependents and manual retry are covered. |
| F — CLI process kill and replacement recovery visible in graph | PASS | Browser observed interruption and recovery after an isolated CLI worker SIGKILL; seven earlier checkpoints stayed at attempt 1. |
| G — job retrieval wait and manual continuation | PASS | Actual worker reaches `WAITING_FOR_INPUT`, existing continuation operation retains earlier checkpoints and resumes. |
| H — historical replay does not mutate execution | PASS | Replay is derived by a pure client reducer from GET-only stored events; bounded replay tests pass and no mutation/provider path is invoked. |
| I — two-session privacy and active-session revocation | PASS | Existing two-session result privacy plus snapshot/attempt/stream ownership, session expiry/deletion and cleanup tests pass. |
| J — desktop/mobile/themes/keyboard/recovery/no console errors | PASS, development only | Browser checks passed at 320/375/768 px, light/dark themes, mobile navigation, keyboard focus/actions, recovery and zero console errors. |
| K — configured OpenAI analysis reflected in the live graph | PASS | With the user's approval, one synthetic-fixture OpenAI analysis completed all three provider requests and the durable worker. The browser screenshot captured the actual `Live AI (OpenAI)` run graph receiving persisted events; the temporary session was deleted after completion. |

Focused evidence is in `backend/tests/test_observation_{snapshots,streams,workers}.py`
and `artifacts/applyflow/src/features/execution/execution.test.ts`. Whole-suite
results are recorded above. The development preview check used a temporary
synthetic session, then deleted it: same-origin SSE returned `200`, correct
stream/cache/proxy headers, 20 events and terminal close in about 1.03 seconds.
That short workflow did not need a heartbeat; a focused test covers heartbeat
delivery. Replit's current public deployment documentation does not guarantee
SSE buffering or connection duration, so this does **not** establish production
compatibility.

### 5. Screenshots and browser verification boundary

- `generated-artifacts/phase4-overview.jpg` — responsive overview and current
  phase labels.
- `generated-artifacts/phase4-architecture.jpg` — static architecture versus
  per-run execution, desktop.
- `generated-artifacts/phase4-architecture-mobile.jpg` — mobile architecture
  layout.
- `generated-artifacts/phase4-openai-live-graph.png` — signed-in live graph from
  the approved, synthetic-fixture OpenAI run.

The anonymous, public architecture view was visually inspected at desktop and
402-pixel mobile widths. A signed-in browser screenshot of one real OpenAI run
was captured while it was live at
`generated-artifacts/phase4-openai-live-graph.png`; the same synthetic run
completed in the durable worker. The run session was then deleted. The
The end-of-run history/results/replay journey, keyboard interactions, mobile run
view and dark theme are verified in the Phase 4.1 section below. The overview
preview shows Vite connection and React DevTools informational messages.

### 6. Final commands

- `python -m pytest backend/tests -q --tb=short` — **198 passed**.
- `pnpm --filter @workspace/applyflow test` — **48 passed**.
- `pnpm -w run typecheck` — passed.
- `python -m scripts.export_workflow_contract && pnpm --filter @workspace/api-spec run codegen` — passed.
- Vite production build — passed; upstream source-map/pure-annotation warnings remain and are assessed below.
- Authenticated development-preview SSE compatibility smoke — passed as detailed above.
- One approved synthetic OpenAI analysis — all three provider calls and the durable worker completed; its temporary session was deleted.

### 7. Phase 5 status note

The Phase 5 brief was supplied after this Phase 4.1 report. Partial tracker
backend/dashboard changes now exist, but the tracker UI, tests, browser journey
and acceptance checks remain incomplete. No applications are submitted or
marked Applied automatically.

## Phase 4.1 — verification and stabilization

### Summary

The remaining development browser journeys now pass against the real application,
PostgreSQL records, and isolated deterministic workers. No live AI calls were
repeated. Public deployment and production SSE compatibility remain deferred.

### Browser scenarios A–H

| Scenario | Status | Evidence |
| --- | --- | --- |
| A — refresh during execution | PASS | Refreshed after seven successful checkpoints; same run ID and checkpoint state returned, then the final step completed at attempt 1. Graph statuses, step counts and event rows matched the persisted snapshot/history. |
| B — SSE loss and reconnect | PASS | Aborted only the browser SSE route; worker continued. Polling fallback appeared; manual reconnect returned to live, then terminal close. Displayed observation sequence matched persisted ordered rows with no duplicates. |
| C — transient failure and retry | PASS | Injected one rate limit into an isolated deterministic run. Retry deadline and RETRYING state appeared; five earlier checkpoints remained at attempt 1; target step completed on attempt 2. |
| D — worker crash and recovery | PASS | Sent SIGKILL to the isolated worker during the delayed final step, recovered its expired lease, and started a replacement. Browser showed interruption/resume events; the first seven checkpoints remained unchanged and the final step completed on attempt 2. |
| E — history, result and replay | PASS | Opened completed history, selected a step through the list, compared attempt count and timing with the snapshot, opened persisted results, and operated replay play/pause/back/forward. Snapshot watermark/checkpoints did not change; no mutation or external provider request occurred. |
| F — mobile workflow experience | PASS | At 320, 375 and 768 px there was no page-level horizontal overflow; mobile list, inspector and timeline stayed usable. Cancel, light/dark theme, mobile navigation and zero browser-console errors were verified. |
| G — keyboard accessibility | PASS | At 320 px, Tab traversal reached the list toggle and a step row; visible focus was present. Keyboard selection opened the inspector; mobile manual input, retry and Escape-to-close dialog/focus restoration worked. Replay controls are also keyboard-operable in E. |
| H — ownership and sensitive-data isolation | PASS | A second session received 404 for snapshot, observations, attempts and event stream. Deleting the owner session cleared the active run view. A synthetic raw-source sentinel appeared in neither safe observation payloads nor browser logs. |

### Regression verification

| Check | Result |
| --- | --- |
| `pnpm --filter @workspace/applyflow test:e2e` | **8 passed** using Chromium and isolated real PostgreSQL sessions/queues. |
| `python -m pytest backend/tests -q --tb=short` | **198 passed**. |
| `pnpm --filter @workspace/applyflow test` | **48 passed**. |
| `pnpm run typecheck` | Passed workspace TypeScript and Python checks. |
| `PORT=22185 BASE_PATH=/ pnpm --filter @workspace/applyflow run build` | Passed; 2,015 modules transformed. |
| `python -m alembic -c backend/alembic.ini check` | **No new upgrade operations detected.** |
| `git diff --check` | Passed after final changes. |

### Issues found and fixes

- Mobile step-inspector summary rows could force the document wider than 320 px.
  Constrained their grid/row contents without hiding the inspector.
- At 768 px, the page header placed a wide control group beside its title and
  overflowed by 9 px. The side-by-side header layout now waits until the wider
  desktop breakpoint.
- Browser fixtures that intended a complete analysis initially used a remote
  URL instead of deterministic pasted job text. The isolated fixture now uses
  known local job text; manual-input scenarios still start without it.

### Build-warning assessment

The production bundle succeeds. Vite still emits source-map location warnings
for the existing Radix tooltip/sheet wrappers and removes two upstream Zod
`@__PURE__` annotation comments that Rollup cannot interpret at their positions.
These are build-time diagnostic/tree-shaking warnings, not runtime failures or
application security findings; no dependency upgrade was warranted. Browser
journeys completed without console errors. The output has no generated source
maps configured, so these warnings do not break deployed source-map delivery.
The largest built frontend chunk is 464.86 kB (146.70 kB gzip); the run-status
chunk is 327.90 kB (101.46 kB gzip). This is a measured bundle size, not a
production performance or deployment audit.

### Browser evidence and boundaries

- `generated-artifacts/phase4-browser/refresh-recovered-run.png`
- `generated-artifacts/phase4-browser/mobile-dark-architecture.png`
- `generated-artifacts/phase4-openai-live-graph.png` — earlier, user-approved
  live synthetic-fixture OpenAI run; not repeated in Phase 4.1.
- Public/prod proxy behavior and persistent-worker supervision remain unverified
  until a future explicitly authorized deployment phase.

## Phase 6 final report — Reliability Lab

### Scope and boundaries

Phase 6 was authorized independently of Phase 5. The Reliability Lab now
provides two fictional samples and five fixed, server-defined scenarios. It
creates ordinary owner-scoped PostgreSQL workflow runs and uses the existing
durable worker, leases, checkpoints, attempts, timing, ordered events and
retry/resume/cancel endpoints. The browser cannot provide arbitrary steps,
failure payloads, durations, workflow configuration or sample text. Sample
content is not parsed, scored, submitted, sent to live AI or used as real
analysis input. Lab metadata is stored in existing JSONB configuration; no
Phase 6 database migration was added.

Phase 5 remains partial and unverified. Its existing changes were preserved.
Phase 7, production migration and publishing were not started.

### Acceptance scenarios

| Scenario | Result |
| --- | --- |
| Fixed sample catalog, invalid-control rejection, CSRF and idempotency | PASS — fixed IDs only; extra fields and unknown IDs rejected; owner-scoped replay/conflict behavior verified. |
| Owner isolation and active-run bound | PASS — foreign owners cannot list/read runs; one active Lab run per owner is enforced. |
| Automatic timeout and local rate-limit retries | PASS — server stores retry state/deadline and actual attempt timings; completed checkpoints are preserved. |
| Manual retry | PASS — explicit retry resumes the failed step while retaining earlier checkpoints and history. |
| Pause/resume | PASS — wait state persists without collecting candidate/job input; explicit resume continues the same run. |
| Cancellation | PASS — standard cancel path stops the selected run, retains completed checkpoints and leaves the worker process running. |
| Worker process crash and replacement | PASS — expired lease recovery records interruption; replacement completes without repeating successful checkpoints. |
| Session deletion | PASS — deleting the anonymous session removes its Lab run and blocks further owner reads. |
| Browser journey and privacy | PASS — real run status, live execution link and recovery actions exercised; no OpenAI request or provider event occurred. |
| Responsive layout | PASS — 320, 375, 768 and 1440 px Lab layout; 320, 375 and 768 px detail layout showed no page-level horizontal overflow. |

### Verification commands

- `python -m pytest backend/tests -q --tb=short` — **207 passed**.
- `pnpm --filter @workspace/applyflow test` — **48 passed**.
- `pnpm run typecheck` — passed workspace TypeScript and Python checks.
- `pnpm --filter @workspace/applyflow exec playwright test --config playwright.config.ts e2e/phase6.spec.ts` — **1 browser journey passed** using the actual API, PostgreSQL and worker.
- `PORT=22185 BASE_PATH=/ pnpm --filter @workspace/applyflow build` — passed.
- `python -m scripts.export_workflow_contract && pnpm --filter @workspace/api-spec run codegen` — passed.

Vite still reports the existing Radix tooltip/sheet source-map location warnings
and upstream Zod annotation-position warnings. They do not prevent the build or
the browser flow. Production proxy behavior, published availability and
always-on worker supervision remain unverified.

### Browser evidence

- `generated-artifacts/phase6-browser/completed-rate-limit-run.png` — completed
  real-worker run with the persisted run summary and recovery panel.
