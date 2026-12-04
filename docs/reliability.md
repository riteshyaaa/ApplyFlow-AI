# Phase 2 reliability verification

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
- No real resume, remote URL, paid AI, SSE, tracker, public failure lab or production deployment has been tested/enabled.
