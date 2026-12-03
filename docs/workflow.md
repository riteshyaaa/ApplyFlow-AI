# Workflow lifecycle and durability contract — planned for Phase 2

No workflow worker or lifecycle runtime is implemented in Phase 1.

## Dependencies

1. Validate input
2. Parse resume
3. Retrieve job description (pasted text skips network, not validation)
4. Extract job requirements
5. Analyze candidate compatibility
6. Generate requested materials
7. Validate results
8. Persist final results

## Legal run transitions

| From | To | Cause |
| --- | --- | --- |
| QUEUED | RUNNING, CANCELED | Worker claim or cancellation |
| RUNNING | RETRYING, WAITING_FOR_INPUT, COMPLETED, FAILED, CANCELED, INTERRUPTED | Step outcome, cancellation or ownership loss |
| RETRYING | RUNNING, FAILED, CANCELED, INTERRUPTED | Persisted retry deadline, exhaustion or interruption |
| WAITING_FOR_INPUT | QUEUED, CANCELED | Valid owner-provided missing input or cancellation |
| FAILED | QUEUED | Explicit authorized retry after resolution |
| INTERRUPTED | QUEUED, CANCELED | Lease recovery or owner cancellation |
| COMPLETED, CANCELED | none | Terminal |

Step states: PENDING → RUNNING → SUCCEEDED; RUNNING → RETRYING → RUNNING; RUNNING → FAILED or CANCELED. Pending dependent steps may become SKIPPED/CANCELED. A manual recovery requeues only incomplete/failed steps, retaining attempt history and completed checkpoints. Central transition functions must reject all unspecified transitions.

## Retry and ownership policy

Three total attempts per step by default. Transient network errors, 429 and 502/503/504 use persisted exponential backoff with jitter and bounded Retry-After. Permanent input/auth/schema errors do not auto-retry. All requests and steps have timeouts. Cancellation is a database flag checked between operations and during retry waits.

A worker claims a run transactionally with an expiring lease, renews by heartbeat and checks lease ownership on writes. Recovery identifies expired ownership, records interruption/recovery and resumes from the earliest safe incomplete step. External calls remain at-least-once.

## Events and SSE

Persist events before publishing: workflow.created/started/waiting_for_input/interrupted/resumed/completed/failed/canceled and step.started/completed/failed/retry_scheduled/skipped. Payloads include ordered event ID, run, step, actual state, UTC timestamp, attempt, measured duration, safe message and bounded metadata.

SSE accepts Last-Event-ID or a cursor, sends heartbeats, replays missed owner-authorized events, closes on disconnect and supports snapshot reconciliation. Frontend deduplicates by event ID; polling is the fallback. Historical playback uses persisted order and a visible replay label.
