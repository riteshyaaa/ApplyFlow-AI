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

## Durable workflow API (Phase 2 retained; Phase 3 analysis added)

All paths below are relative to `/api`. Establish a session with GET `/v1/session`; send the returned `csrf_token` in `X-CSRF-Token` for every POST. Never use another session's CSRF token. The owner is derived exclusively from the HttpOnly cookie.

| Method/path | Behavior |
| --- | --- |
| POST `/v1/runs` | 202 **after commit** of run, eight steps and created/queued events; Location + Idempotency-Replayed headers. |
| GET `/v1/runs?limit=20&offset=0&status=QUEUED` | Owner-only list, total, bounded limit (1–100), offset (0–100000), optional state filter. |
| GET `/v1/runs/{run_id}` | Current persisted state, timestamps, sanitized error, retry deadline and final synthetic payload or analysis-result availability marker. |
| GET `/v1/runs/{run_id}/steps` | Ordered steps, checkpoint data, summaries and full ordered attempt history. |
| GET `/v1/runs/{run_id}/history?cursor=0&limit=50` | Events after a per-run sequence cursor; next_cursor + has_more; limit 1–200. |
| POST `/v1/runs/{run_id}/retry` | Explicit FAILED → QUEUED; new automatic attempt budget for failed steps, retained history/checkpoints. |
| POST `/v1/runs/{run_id}/resume` | INTERRUPTED or synthetic WAITING_FOR_INPUT → QUEUED; JOB_INPUT_REQUIRED must use provide-input. |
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

For synthetic requests only the idempotency key is required; defaults are above. Analysis requests explicitly use workflow_type resume_analysis and the typed analysis input below. Unknown fields/types/versions, raw file bytes in runs, owner IDs, queues and failure controls are rejected. Configuration bounds: 1–5 attempts, base 0.01–30 seconds, maximum delay 0.01–120 seconds, timeout 0.05–60 seconds.

Idempotency: identical normalized payload + same owner/key returns the existing run with 202; a changed payload returns 409. Different owners may use the same key independently. Replays do not consume creation quota. Keys are case-sensitive, 8–128 characters, ASCII letters/digits/underscore/dot/colon/hyphen.

Errors: 401 invalid/expired session, 403 CSRF/origin rejection, identical 404 for missing/foreign run, 409 conflicting key/state or resource cap, 422 invalid fields, 429 durable owner creation throttle (Retry-After: 60), 503 database failure. Private responses use no-store and never expose lease identity or test configuration.

Schema generation: `python -m scripts.export_workflow_contract` regenerates the typed FastAPI workflow fragment referenced by `lib/api-spec/openapi.yaml`; then run `pnpm --filter @workspace/api-spec run codegen`. The fixed Phase 1 operation names remain compatible. The runtime `/api/openapi.json` is also available.

## Phase 3 processing API

| Method/path | Behavior |
| --- | --- |
| GET `/v1/capabilities` | Public safe feature/provider availability, upload/text/question limits, supported hosts and privacy notice. Configuration is not a provider health guarantee. |
| POST `/v1/resumes` | `{text}` → 201 cleaned durable resume reference, extracted text and warnings. |
| POST `/v1/resumes/upload` | Multipart `file` PDF/TXT → 201 resume; no original retained. |
| GET `/v1/resumes/{resume_id}` | Owner-only extracted text and metadata. |
| DELETE `/v1/resumes/{resume_id}` | Deletes resume and linked private runs/results/history; fences active work. |
| GET `/v1/runs/{run_id}/results` | 200 validated profile/job/compatibility/materials/usage only when completed; 409 unavailable, 404 missing/foreign. |
| POST `/v1/runs/{run_id}/provide-input` | `{description,idempotency_key}` resumes JOB_INPUT_REQUIRED, retaining parsed resume and immutable creation fingerprint. |

Example analysis creation, after obtaining an owned resume ID:

```json
{
  "workflow_type": "resume_analysis",
  "workflow_version": 1,
  "idempotency_key": "my-analysis-001",
  "input_data": {
    "resume_id": "<owned UUID>",
    "job": {"description": "Required skills\nPython\nReact\nResponsibilities\nBuild reliable applications."},
    "provider": "openai",
    "ai_consent": true,
    "materials": ["professional_summary", "cover_letter"],
    "screening_questions": []
  }
}
```

`provider` defaults to openai and requires consent; explicitly select
deterministic_test for local non-AI processing. Missing credentials never switch
providers. Job title/company/location and a supported URL are optional. Description
text takes precedence over retrieval. Default analysis step timeout is 60 seconds.
Resume schema bounds are 50,000 characters; job text 40,000; ten screening
questions of 1,000 characters; selected material types are unique. Deployment
configuration can lower these ceilings. Default concurrent analyses: two.
413 denotes upload/request length excess; 422 malformed/unsupported documents.
Deletion is also a CSRF-protected mutation. See [processing.md](processing.md).

## Phase 4 execution observation

| Method/path | Behavior |
| --- | --- |
| GET `/v1/runs/summaries?limit=20&offset=0&status=...` | Owner-scoped, paginated execution history across synthetic and analysis runs. |
| GET `/v1/runs/{run_id}/snapshot` | Consistent owner-only run, versioned definition, steps, bounded attempts, safe counts and server watermark. Final results/checkpoint content are not included. |
| GET `/v1/runs/{run_id}/observations?cursor=0&limit=100&through=...` | Safe page over the existing durable event sequence; `through` bounds snapshot history. |
| GET `/v1/runs/{run_id}/attempts?step_key=...&limit=50&offset=0` | Owner-only paginated attempts; latest 50 are also present in each snapshot step. |
| GET `/v1/runs/{run_id}/events?cursor=...&cursor_run_id=...` | Same-origin cookie-authorized SSE. `Last-Event-ID` takes precedence. Event IDs are `<run-uuid>:<sequence>`. |

SSE emits `workflow_event` messages for committed, allowlisted observations and
`stream_closed` controls; heartbeat comments are not workflow events. Default
limits are three streams per session, 20 per process, 1-second DB polling,
10-second heartbeats, 100-event batches and 300-second stream rotation. Cursor
format, cleanup and security details are in [observability.md](observability.md).
Streaming caps are process-local; public infrastructure compatibility is not
verified by the development-preview check.

## Phase 6 Reliability Lab

| Method/path | Behavior |
| --- | --- |
| GET `/v1/reliability-lab/catalog` | Public fixed fictional samples and named scenarios; no session required. |
| POST `/v1/reliability-lab/runs` | CSRF-protected creation of one owner-scoped deterministic workflow from a catalog sample and scenario ID; returns 202 after commit. |
| GET `/v1/reliability-lab/runs?limit=10&offset=0` | Owner-scoped page of lab runs only (limit 1–50). |
| GET `/v1/reliability-lab/runs/{run_id}` | Owner-scoped catalog identity and current persisted workflow state; absent/foreign/non-lab runs return the same 404. |

Example create body:

```json
{
  "idempotency_key": "lab-run-001",
  "sample_id": "analyst-sample-v1",
  "scenario_id": "rate_limit_retry"
}
```

The API, not the browser, chooses the workflow definition, step, adapter behavior,
retry policy and bounded timing. Allowed sample IDs are
`analyst-sample-v1` and `designer-sample-v1`; allowed scenarios are
`timeout_retry`, `rate_limit_retry`, `manual_retry`, `pause_resume` and
`cancel_running_step`. Arbitrary steps, delay values, provider controls, workflow
configuration and user-supplied sample text are rejected. Existing retry,
resume and cancel routes are reused. At most one nonterminal Lab run is allowed
per owner; identical idempotency replays return the same run.

The catalog content is fictional and illustrative. The deterministic adapter
does not parse or score it, call live AI, contact a provider, or submit an
application. Runs do use the normal durable PostgreSQL queue, worker leases,
attempt history, checkpoints and event log. If no worker claims a run, its state
remains QUEUED. Lab metadata lives in the existing JSONB workflow configuration;
this feature adds no database migration.

## Not enabled after Phase 6

These endpoints remain **not enabled**:

- Applications create/list/PATCH/DELETE with explicit Applied confirmation and normalized URL duplicate checks.
- Dashboard aggregate counts from owner-scoped persisted executions.
- Application-tracker create/list/update/delete and aggregate dashboard metrics.

There is no general-purpose public failure configuration. Both synthetic and
real final results are unavailable until the final fenced persistence transaction
succeeds.
