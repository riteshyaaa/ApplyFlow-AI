# API contracts

## Phase 1 implemented surface

Base: `/api`. Typed client contract: `lib/api-spec/openapi.yaml`. FastAPI interactive reference: `/api/docs`; runtime OpenAPI: `/api/openapi.json`.

| Method/path | Behavior |
| --- | --- |
| GET `/healthz` | Compatibility health alias. |
| GET `/v1/health` | Process liveness; no database dependency. |
| GET `/v1/ready` | Connectivity + required schema; 503 on unavailable dependency. |
| GET `/v1/foundation` | Public phase/scope, planned workflow definitions and implementation roadmap; never execution events. |
| GET `/v1/session` | Return current anonymous session; establish a random isolated session if none is valid. |
| PATCH `/v1/session` | Update current session workspace name/theme, with `X-CSRF-Token`. |
| DELETE `/v1/session` | Delete current owner session/settings and clear cookie, with CSRF; subsequent GET creates a fresh empty session. |

All private responses use `Cache-Control: no-store`. Mutations never accept an owner identifier. Errors have `{error:{code,message,request_id}}`. Request IDs appear in response headers. Cookies are HttpOnly/Secure/SameSite=Lax. API docs distinguish anonymous session credentials from account login.

## Planned versioned contracts

These endpoints are **not enabled** in Phase 1:

- Resume POST/GET/DELETE.
- Runs POST/list/detail, step/attempt/history/results queries; retry/resume/cancel/provide-input mutations.
- Owner-authorized events SSE with replay cursor.
- Applications create/list/PATCH/DELETE with explicit Applied confirmation and normalized URL duplicate checks.
- Dashboard aggregate counts from owner-scoped persisted executions.
- Demo run POST with sample fixtures and per-run failure configuration.

Run creation returns immediately after durable transaction commit. History is paginated. Mutations use owner-scoped idempotency keys. Results are unavailable until the final persistence transaction succeeds.
