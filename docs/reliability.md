# Reliability verification — Phases 2–6

## Executable evidence

Tests run against the project's real **development PostgreSQL**, never SQLite.
Foundation fixtures roll back. Workflow integration tests create unique committed
owners and UUID queues so child processes can share state; cleanup cascades only
those test owners. The ordinary worker consumes `default`, never test queues.
Subprocesses are stopped in finally blocks.

Synchronization uses bounded polling of committed database predicates and
thread barriers with deadlines. Tests do not guess completion from a fixed sleep.
Synthetic adapter delays exercise real timeout/heartbeat/cancellation behavior,
not frontend animation.

| Required scenario | Evidence |
| --- | --- |
| A — success | `test_A_all_eight_steps_checkpoints_durations_and_order`: eight persisted checkpoints, ordered completion events, dependency markers, measured durations and one synthetic result. |
| B — transient retry | Parameterized timeout/rate-limit tests: persisted retry deadline and eligibility metadata, unchanged completed-step attempt counts, second attempt succeeds. Also a separate actual worker restart during retry waiting. |
| C — permanent failure | `test_C_permanent_failure_preserves_completed_dependencies`: no automatic retry, five preserved checkpoints, downstream SKIPPED. |
| D — real crash | Start actual CLI process, wait for three committed checkpoints + fourth RUNNING, SIGKILL, await lease recovery, start replacement, compare original checkpoint/attempt/timing snapshots exactly. |
| E — concurrency | Two actual worker processes on one run; one attempt per step and one completion event/result. Barrier-driven claim race plus forcibly expired stale lease proves old heartbeat/checkpoint rejected after generation changes. |
| F — idempotency | Concurrent POSTs and repository inserts with the same owner/key yield one run/eight steps; changed payload returns 409; different owners may reuse keys. |
| G — cancellation | Cancel a real worker during a delayed step; prior checkpoints retained, pending work never starts, no final result. Also queued/retry/interrupted cancellation cases. |
| H — checkpoint failure | Abort after SQL flush before commit; neither checkpoint, success attempt nor completion event survives. Interruption/recovery and automatic transient checkpoint retry both succeed. |

Additional coverage: full legal/illegal transition matrices; monotonic duration
bounds; output validation; actual execution timeouts; exhausted automatic budgets;
manual new cycles; interrupted attempts count against the budget; explicit waiting/
resume; unsupported persisted definitions; Retry-After beyond policy cap; database
uniqueness; CSRF/origin/session controls; cross-owner API privacy; pagination;
durable creation quotas; session deletion fencing; secure failure-control gating.

See [PROGRESS.md](../PROGRESS.md) for the executed command results and final
PASS/FAIL/NOT VERIFIED matrix. An automated test being present is not itself a
claim it passed.

## Operational expectations and limits

- Worker down: API still creates durable QUEUED runs. No work executes until a worker starts.
- Database down: API returns safe failure; worker fails closed and abandons uncertain ownership for lease recovery.
- Lease lost: old worker cannot checkpoint or renew; pending external work may still finish remotely.
- Process crash after external response but before checkpoint: external operation may repeat. No exactly-once claim.
- Repeated crashes: interrupted attempts consume the same three-total-attempt default budget, then require manual retry.
- Manual retry: no successful dependency is re-executed; failed step gets a new bounded cycle, not erased history.
- Cancel: no checkpoint commits after the cancellation request wins the run lock; already successful checkpoints remain.
- Session delete: owner history intentionally disappears, so no retained audit trail; missing runs cannot be recreated by workers.
- Local subprocess tests do not prove production supervision, proxy behavior, large-scale performance or provider idempotency.
- Phase 3 adds real resume processing and paid AI. Phase 4 adds private SSE and observation. Phase 5 remains partial/unverified; production deployment remains deferred.

## Phase 3 additions

`test_processing_workflows.py` uses the real adapter and PostgreSQL: eight
checkpoints/results, generation-only transient retry, malformed-output bounded
correction, manual job continuation without re-parsing, cancellation, session
deletion fencing and real-result rollback after flush. It starts the actual CLI
worker, waits for five successful real-analysis checkpoints and a running
generation step, SIGKILLs it, recovers the lease, starts a replacement and compares
earlier checkpoint/attempt/timing snapshots exactly.

`test_processing_documents.py` verifies actual PDF/TXT extraction; scoring has
controlled 80-point and normalized/partial/insufficient fixtures. API tests cover
PDF-to-persisted-result, two-session isolation, caps, consent and deletion.
Provider tests use controlled SDK responses/errors, including 429, 503, timeout,
malformed JSON, reserved budgets and cancellation status. URL tests inject DNS
and HTTP responses rather than depending on a live job posting.

Deterministic test-mode faults are trusted Python-only controls with the same
environment gates as Phase 2; live mode ignores them. Synthetic wording does not
replace real text/evidence/scoring/persistence. The separate live verification
uses actual OpenAI calls, not fault fixtures. See PROGRESS.md for results and
limits. Remote AI completion/charges can repeat after an ambiguous crash even
though fenced database results cannot duplicate.

## Phase 4 streaming and observer verification

`test_observation_snapshots.py`, `test_observation_streams.py` and
`test_observation_workers.py` exercise the PostgreSQL-backed snapshot/event
projection and the actual CLI worker. Coverage includes locked snapshot and
watermark consistency during a competing writer, safe scalar projection,
malformed/future/wrong-run cursors, Last-Event-ID replay, bounded resource
limits, session expiry/deletion, no open DB connection while disconnected,
commit-during-replay delivery, transient retries, permanent failure/manual
recovery, manual JD continuation, browser disconnect without worker impact,
and SIGKILL/replacement retaining earlier checkpoints. Exact executed results
and scenario-by-scenario status are in [PROGRESS.md](../PROGRESS.md).

The reducer/replay Vitest suite covers validation, deduplication, sequence gaps,
snapshot races, stale run guards, bounded backoff and immutable historical
projection. It does not substitute for authenticated browser interaction.
Production SSE behavior and full UI keyboard/mobile testing are not claimed
without their own verification.

## Phase 6 public Reliability Lab

The Lab exposes two fixed fictional samples and five fixed scenarios. Its
owner-scoped API creates normal durable deterministic runs; the browser does
not provide arbitrary failure controls or fabricate progress. Scenario coverage
uses the real worker and PostgreSQL:

| Scenario | Expected persisted behavior |
| --- | --- |
| Timeout retry | First adapter attempt exceeds the bounded step timeout; server stores retry and the second attempt completes. |
| Rate-limit retry | Fixed local retryable response creates a durable retry deadline; next attempt completes. |
| Manual retry | One permanent adapter failure reaches FAILED; explicit retry preserves earlier checkpoints and completes. |
| Pause/resume | A wait-state signal reaches WAITING_FOR_INPUT without collecting input; explicit resume preserves completed checkpoints. |
| Cancel running step | Fixed short adapter delay permits the existing run-level cancel endpoint to stop that run, not the worker. |
| Worker crash/replacement | SIGKILL during the bounded step and lease recovery retain prior checkpoints; replacement completes on a later attempt. |

`backend/tests/test_reliability_lab_api.py` covers the catalog, CSRF, rejection
of arbitrary controls, idempotency, owner isolation, active-run limits, session
deletion, automatic retry, manual recovery, pause/resume, cancellation and
actual worker crash recovery. `artifacts/applyflow/e2e/phase6.spec.ts` exercises
the browser flow with the real API and worker, and checks mobile widths. Passing coverage is recorded in
[PROGRESS.md](../PROGRESS.md); until each command is run, test presence alone is
not evidence of a pass.
