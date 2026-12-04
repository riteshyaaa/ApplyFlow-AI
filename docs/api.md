# API contracts

## Foundation surface (retained)

Base: `/api`. Typed client contract: `lib/api-spec/openapi.yaml`. FastAPI interactive reference: `/api/docs`; runtime OpenAPI: `/api/openapi.json`.

| Method/path | Behavior |
| --- | --- |
| GET `/healthz` | Compatibility health alias. |
| GET `/v1/health` | Process liveness; no database dependency. |
| GET `/v1/ready` | Connectivity + required schema; 503 on unavailable dependency. |
| GET `/v1/foundation` | Public phase/scope, planned workflow definitions and implementation roadmap; never execution events. |
| GET `/v1/session` | Return current anonymous session; establish a random isolated session if none is valid. |
| PATCH `/v1/session` | Update current session workspace name/theme, with `X-CSRF-Token`. |
| DELETE `/v1/session` | Delete owner session, preferences and all owned workflows/steps/attempts/events by cascade; clear cookie. Active workers lose ownership. Requires CSRF. |

All private responses use `Cache-Control: no-store`. Mutations never accept an owner identifier. Errors have `{error:{code,message,request_id}}`. Request IDs appear in response headers. Cookies are HttpOnly/Secure/SameSite=Lax. API docs distinguish anonymous session credentials from account login.

## Phase 2 implemented development workflow API

All paths below are relative to `/api`. Establish a session with GET `/v1/session`; send the returned `csrf_token` in `X-CSRF-Token` for every POST. Never use another session's CSRF token. The owner is derived exclusively from the HttpOnly cookie.

| Method/path | Behavior |
| --- | --- |
| POST `/v1/runs` | 202 **after commit** of run, eight steps and created/queued events; Location + Idempotency-Replayed headers. |
| GET `/v1/runs?limit=20&offset=0&status=QUEUED` | Owner-only list, total, bounded limit (1–100), offset (0–100000), optional state filter. |
| GET `/v1/runs/{run_id}` | Current persisted state, timestamps, sanitized error, retry deadline and synthetic final result if completed. |
| GET `/v1/runs/{run_id}/steps` | Ordered steps, checkpoint data, summaries and full ordered attempt history. |
| GET `/v1/runs/{run_id}/history?cursor=0&limit=50` | Events after a per-run sequence cursor; next_cursor + has_more; limit 1–200. |
| POST `/v1/runs/{run_id}/retry` | Explicit FAILED → QUEUED; new automatic attempt budget for failed steps, retained history/checkpoints. |
| POST `/v1/runs/{run_id}/resume` | INTERRUPTED or WAITING_FOR_INPUT → QUEUED; no replacement input in Phase 2. |
| POST `/v1/runs/{run_id}/cancel` | Persistent request; immediate for queued/retry/interrupted/waiting states, cooperative acknowledgement while running. |

Minimal create body:

```json
{
  "workflow_type": "deterministic_development",
  "workflow_version": 1,
  "idempotency_key": "my-development-run-001",
  "input_data": {"sample_id": "engine-sample-v1"},
  "configuration": {
    "max_attempts": 3,
    "backoff_base_seconds": 0.5,
    "max_retry_delay_seconds": 30,
    "step_timeout_seconds": 10
  }
}
```

Only the idempotency key is required; other fields default as above. Unknown fields, arbitrary workflow types, raw resume/job data, owner IDs and failure controls are rejected. Configuration bounds: 1–5 attempts, base 0.01–30 seconds, maximum delay 0.01–120 seconds, timeout 0.05–60 seconds.

Idempotency: identical normalized payload + same owner/key returns the existing run with 202; a changed payload returns 409. Different owners may use the same key independently. Replays do not consume creation quota. Keys are case-sensitive, 8–128 characters, ASCII letters/digits/underscore/dot/colon/hyphen.

Errors: 401 invalid/expired session, 403 CSRF/origin rejection, identical 404 for missing/foreign run, 409 conflicting key/state or resource cap, 422 invalid fields, 429 durable owner creation throttle (Retry-After: 60), 503 database failure. Private responses use no-store and never expose lease identity or test configuration.

Schema generation: `python -m scripts.export_workflow_contract` regenerates the typed FastAPI workflow fragment referenced by `lib/api-spec/openapi.yaml`; then run `pnpm --filter @workspace/api-spec run codegen`. The fixed Phase 1 operation names remain compatible. The runtime `/api/openapi.json` is also available.

## Later contracts — not enabled

These endpoints remain **not enabled** in Phase 2:

- Resume POST/GET/DELETE.
- Real analysis results, uploads, input replacement and provide-input mutations.
- Owner-authorized events SSE with replay cursor.
- Applications create/list/PATCH/DELETE with explicit Applied confirmation and normalized URL duplicate checks.
- Dashboard aggregate counts from owner-scoped persisted executions.
- Demo run POST with sample fixtures and per-run failure configuration.

There is no SSE endpoint, analysis form or public failure configuration. The synthetic final result is unavailable until the final persistence transaction succeeds.
