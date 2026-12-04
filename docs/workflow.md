# Workflow lifecycle and durability contract — implemented Phase 2

The standalone worker executes deterministic development fixtures only. No AI,
resume parser, network job retrieval or analysis results are implemented.
Runtime sources are separated into definitions, adapters, state transitions,
retry classification, transactional persistence, orchestration and CLI worker.

## Dependencies

Versioned type `deterministic_development`, version 1:

1. `validate_input`
2. `parse_resume`
3. `retrieve_job`
4. `extract_requirements`
5. `analyze_compatibility`
6. `generate_materials`
7. `validate_results`
8. `persist_results`

Each adapter context includes typed fixture input, attempt counters and **only
persisted successful dependency checkpoints**. Each validated result identifies
the development adapter, current step and deterministic dependency markers.
These names describe future processing boundaries, not implemented resume/AI
capabilities. Adapters cannot advance states or write checkpoints themselves.

## Legal run transitions

| From | To | Cause |
| --- | --- | --- |
| QUEUED | RUNNING, CANCELED | Worker claim or cancellation |
| RUNNING | RETRYING, WAITING_FOR_INPUT, COMPLETED, FAILED, CANCELED, INTERRUPTED | Step outcome, cancellation or ownership loss |
| RETRYING | RUNNING, FAILED, CANCELED | Persisted retry deadline, exhaustion or cancellation; no lease while waiting |
| WAITING_FOR_INPUT | QUEUED, CANCELED | Valid owner-provided missing input or cancellation |
| FAILED | QUEUED | Explicit authorized retry after resolution |
| INTERRUPTED | QUEUED, CANCELED, FAILED | Recovery, cancellation, or interruption exhausted the automatic attempt budget |
| COMPLETED, CANCELED | none | Terminal |

Step transitions:

| From | To |
| --- | --- |
| PENDING | RUNNING, SKIPPED, CANCELED |
| RUNNING | SUCCEEDED, RETRYING, FAILED, CANCELED |
| RETRYING | RUNNING, FAILED, CANCELED |
| FAILED, SKIPPED | PENDING, only explicit owner retry/resume |
| SUCCEEDED, CANCELED | none |

Manual recovery never erases previous attempts or successful checkpoints.
Central validators reject every unspecified transition, including self-loops.
FAILED runs and WAITING_FOR_INPUT require explicit owner recovery; automatic
interruption recovery is permitted within the same attempt budget.

## Retry and ownership policy

Three **total** attempts per step per automatic retry cycle by default; even
INTERRUPTED attempts count. Exhausted interruptions fail safely rather than
creating an unbounded fourth attempt. A manual retry resets the failed step's
cycle counter, not its lifetime counter/history. Resume after an ordinary
interruption continues its existing budget. Resume from WAITING_FOR_INPUT
requeues the failed/waiting step with a fresh cycle.

Transient network/database transport errors, timeouts, temporary unavailability
and explicitly classified rate limits are retryable. Unknown errors, invalid
structured results, unsupported persisted definitions/configuration, input/auth
and permanent processing errors are not. Messages are mapped from fixed
application codes, never copied from exception text.

Backoff is `min(cap, base * 2^(cycle_attempt-1))` with equal jitter (50–100%).
Supported Retry-After is nonnegative relative seconds from the trusted adapter:
the selected delay is at least Retry-After. A value exceeding the configured
maximum fails with RETRY_AFTER_EXCEEDS_POLICY for explicit later recovery,
instead of retrying before the provider permits. Absolute retry deadlines use
PostgreSQL time and survive restarts. RETRYING releases the worker slot/lease.

Step timeout applies separately to every adapter invocation. Durations of normal
attempts use monotonic time; interruption durations recovered by another process
use nonnegative database wall-clock elapsed time, explicitly labeled in events.
Step timing fields describe the latest attempt; full history retains all attempts.

A worker claims a due run with FOR UPDATE SKIP LOCKED, changes state and increments
the lease generation in one transaction. It renews by heartbeat. Every mutation
rechecks worker identity/generation, RUNNING state, lease deadline and cancellation
under the run row lock. Database time avoids correctness dependence on worker
clock alignment. Configuration requires heartbeat < half the lease duration.

Recovery locks expired RUNNING or released INTERRUPTED runs, records interrupted
attempts, preserves all successful checkpoints, invalidates old fencing tokens
and requeues the first incomplete step when its budget permits. SIGTERM/SIGINT
perform cooperative interruption; SIGKILL uses expiration recovery.

Cancellation is checked before each step/checkpoint/heartbeat and before claims.
Queued/retry/interrupted/waiting runs cancel immediately. A running request is
persisted and the worker acknowledges cooperatively; the cancellation flag
prevents a concurrent success checkpoint from winning afterward. Cancellation
preserves prior successful steps. After session deletion all writes are fenced,
but cancellation of an external request is still cooperative.

No transaction spans adapter execution. The async adapter must use bounded,
nonblocking I/O and support cancellation where possible. An external operation
may continue remotely until its own timeout/completion even after local
cancellation. Phase 3 reserves a run-wide call budget before requests and records
safe usage; no provider-side exactly-once or billing-idempotency claim is made.
This is **at-least-once** work, never exactly-once external execution.

## Events and future SSE

Persisted events include workflow.created/queued/started/waiting_for_input/
interrupted/resumed/completed/failed/cancellation_requested/canceled and
step.started/completed/failed/retry_scheduled/interrupted/skipped/canceled.
Additional workflow.retry_scheduled and step.requeued events clarify scheduling
and explicit recovery. Sequence allocation is protected by the run row lock.
Checkpoint/event/attempt updates roll back together; final result/state/completion
join the final checkpoint transaction.

Retry events contain step key, lifetime attempt number, safe error code/message,
retry eligibility, delay and next-attempt timestamp. All timestamps and durations
are actual backend measurements. Event summaries never contain raw inputs or
credentials. Structured logs are written after transaction commit.

REST history provides ordered cursor replay now. SSE/Last-Event-ID, stream
heartbeats, React Flow, live reconciliation and historical playback UI remain
Phase 4 plans, not implemented or verified.

Phase 3 adds actual polling and basic results, not SSE or a live graph.
Versioned real-analysis checkpoints, provider retries and idempotent manual
job continuation are documented in [processing.md](processing.md).
