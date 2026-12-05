# Phase 4 — execution observability

## Authority and snapshot consistency

PostgreSQL remains the only workflow-state and event authority. The existing
run, step, attempt and monotonically ordered `workflow_events` rows are reused;
there is no second event store, broker, Redis or notification dependency.

Every engine and control writer acquires the run row lock before changing
workflow state. A snapshot reads the owned run `FOR UPDATE`, then its ordered
steps, bounded attempts, definition, job header and event watermark in the same
short transaction. That lock serializes it with every writer, so the status,
steps and watermark describe one committed state. The response ends before any
browser streaming begins. Unsupported historical definitions retain stored
step order and report dependencies as unknown rather than inventing them.

Snapshots omit final results and raw checkpoints. Step input/output projections
contain only source labels, counts, safe scalar summaries and the existence of
a checkpoint. Attempt detail is initially bounded to the latest 50 per step;
the owner-authorized attempts endpoint paginates the full durable record.

## Event compatibility and privacy

New writes add `schema_version: 2` and measured step/attempt status, duration,
checkpoint availability, and attempt number to the existing JSON event payload.
No DDL is needed. Old rows remain readable and are projected as schema 1.
Projection uses an explicit field allowlist and fixed safe error descriptions;
raw checkpoint objects, prompts, resume/job text, request data and arbitrary
messages never enter the SSE or observation response.

The canonical observer event contains run ID, per-run sequence, type, optional
step/attempt/status/duration/checkpoint fields, UTC creation time, short
description and bounded safe metadata. It does not expose the database event
ID. SSE IDs are `run-uuid:sequence`, which lets the endpoint reject cursors for
a different run. `Last-Event-ID` takes precedence over the initial `cursor`;
clients include a matching `cursor_run_id`. Malformed cursors return 422,
future or mismatched cursors return 409 and require a snapshot refresh. Missing
cursors start at zero.

`GET /api/v1/runs/{run_id}/observations` provides safe, bounded pages from the
same ordered log. `through` holds pages to a snapshot watermark. Heartbeats are
SSE comments, not durable events. Each page commits before yielding; the stream
never keeps a database transaction or connection open while sleeping.

## SSE lifecycle and resource limits

The same-origin EventSource uses the existing Secure, HttpOnly session cookie;
no credential is put in a URL. Preflight checks the active session and run
owner before returning `text/event-stream`. Every poll rechecks session expiry,
deletion and ownership. Missing/foreign access closes with a generic
`authorization_revoked` control event. The client clears its private in-memory
state and stops reconnecting.

Default per-process limits are three streams per session and 20 globally;
configuration bounds them to five and 100. Polling defaults to one second,
heartbeats to 10 seconds, batches to 100 events (maximum 200), and a stream is
rotated after five minutes. The client has its own event-memory and page bounds.
Limits are process-local, not a distributed production quota. Clients recover
from rotation using their persisted event cursor. After the workflow reaches a
terminal state, committed events drain through the watermark and the connection
closes. Waiting-for-input streams remain available for manual continuation.

Responses set `Cache-Control: no-store` and `X-Accel-Buffering: no`. Replit's
published-deployment documentation reviewed for this phase does not specify
SSE buffering or connection-duration guarantees. An authenticated stream was
checked through the Replit development preview; this is not evidence of public
deployment compatibility. Production acceptance requires a published target
test and an always-on worker decision. No public deployment was performed.

## Frontend reconciliation and replay

The client fetches a locked snapshot, loads the ordered pre-snapshot history
through its watermark, and subscribes after that watermark. A pure reducer
validates events, deduplicates run/sequence pairs, ignores events at or below
the applied watermark, and requests snapshot plus missed-event recovery on
gaps or malformed input. Route changes and effect cleanup abort fetches, clear
timers and close EventSource. SSE reconnects are bounded; after repeated
failures the UI polls both snapshots and missed events, then periodically tries
to restore SSE. Offline state retains the last-known view and is not reported as
a workflow failure.

The event timeline loads in bounded pages, renders a bounded in-memory window,
and autoscrolls only when the reader is already near the bottom. Historical
replay is a separate client-only projection of a complete event sequence, with
a 2,000-event cap. It cannot call mutation or provider APIs. Older schemas and
incomplete/oversized history are explicitly marked limited or unavailable.

## Architecture decision record: SSE rather than WebSocket

**Decision:** use native same-origin Server-Sent Events for server-to-browser
workflow updates, with the existing authenticated HTTP endpoints for commands.

**Why:** events are one-way, already persisted in PostgreSQL with sequence
numbers, and the application already has cookie-based same-origin auth. SSE
provides standard event IDs, browser reconnect semantics and no new protocol,
broker, custom authorization header or WebSocket proxy path. Mutations remain
ordinary CSRF-protected JSON requests. Short database polls are deliberately
used instead of making PostgreSQL notifications authoritative.

**Trade-offs:** SSE is text-only and connection support depends on deployment
infrastructure. Bounded reconnection and HTTP polling fallback preserve
correctness if streaming is interrupted. Public proxy buffering/duration
behavior is unverified and must be tested before publishing.
