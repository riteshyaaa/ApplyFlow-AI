# Security and privacy

## Foundation controls

- Random opaque anonymous sessions, token hashes at rest, expiration and owner-derived API queries.
- HttpOnly, Secure, SameSite=Lax cookies; no localStorage bearer credentials or password system.
- CSRF token bound to the session and mandatory on POST/PATCH/DELETE; reject foreign-origin mutation requests.
- Pydantic validation with explicit field bounds and forbidden extra fields.
- Parameterized SQLAlchemy queries; no browser-supplied owner field.
- Request-size limits, origin checks, limited session-creation rate, safe errors and request IDs.
- Request logging excludes cookies, authorization headers, query strings, request bodies and personal documents.
- Phase 3 uploads, narrowly allowlisted retrieval and explicitly consented live AI are enabled; the original Phase 2 synthetic interface remains separate.
- Session deletion removes preferences, resumes, jobs, runs, checkpoints, attempts, events, results, materials and provider records; active workers are fenced out and private browser query caches cleared. Loss of the cookie means loss of access; anonymous sessions are not cross-device accounts.

## Phase 2 execution controls

- Cookie-derived owner on every workflow query/control; missing and foreign run IDs return the same 404. No owner input field.
- Pydantic forbids arbitrary workflow versions/types, owner/queue selection and test-injection fields through REST. Only registered synthetic/analysis schemas are accepted; analysis references an owned persisted resume.
- Internal failure controls require **both** APP_ENVIRONMENT=test and WORKFLOW_TEST_CONTROLS=true and are accepted only through trusted Python code. Workers independently recheck these gates. Ordinary development/production requests cannot enable faults.
- Default persistent creation limit: 20 new runs per session/minute and at most 100 retained runs/session, under an owner lock. Idempotent replays bypass new-run quotas. Existing session-creation limiter remains bounded single-process and per observed address.
- Fenced worker writes check lease owner/generation, state, database time and cancellation under row lock. Terminal runs and deleted owners cannot be resurrected.
- Events use fixed safe summaries/markers and classified error messages, never raw exception text, raw request contents, cookies, CSRF values or credentials. Post-commit structured logs include only run ID/event type and safe error class.
- Rate limits are development safeguards, not comprehensive distributed abuse protection. Phase 3 adds a six-call reserved budget, two concurrent analyses/session, bounded source/output/token lengths and explicit live-AI consent. Stronger authentication, per-IP mutation throttling and retention cleanup remain production requirements.

## Phase 3 boundaries and verification

Actual PDF parsing, encrypted/scanned/malformed input, body bounds and upload
spool closure are tested. Every resume/result/material/input continuation uses
cookie-derived ownership and CSRF for mutations. A two-session API test covers
foreign resume GET/DELETE, results and continuation. Deletion fencing and atomic
result rollback are tested against PostgreSQL.

Retrieval permits only exact HTTPS Greenhouse/Lever provider hosts. Scheme,
credentials, port, IP destinations, lookalike hosts, private DNS, restricted
responses and unsafe redirects are tested with controlled transports. Checks
are repeated per hop, with byte/time limits. **No socket-level DNS pinning is
claimed**; trusted-provider host restriction is deliberate. Arbitrary origins
require further controlled-egress work.

Structured provider schemas, exact source-evidence validation, deterministic
scoring, fixed safe events and no AI tools/secret/database context constrain
prompt injection. See the exact local/live attack verification in PROGRESS.md;
one fixture is not comprehensive adversarial testing. Screening answers require
user input; candidate materials reject certain unsupported technology/eligibility
claims, but generic prose is not formally fact-checked. Mandatory human review,
provider-retention uncertainty and incomplete PII redaction remain explicit.

## Risks and later-phase controls

### Phase 4 SSE and observation boundary

Snapshots, attempt pages, history summaries, safe observations and streams
derive ownership only from the existing session cookie; absent and foreign run
IDs return the same not-found response. SSE authenticates before stream headers
are sent and rechecks session expiry/deletion and run ownership on every poll.
No credential appears in a query parameter. Response schemas exclude raw
checkpoints, final results, resume/job text, prompts, stack traces and provider
credentials. New event payloads remain in the existing JSONB table, but the
observer projects a fixed allowlist rather than serializing that payload.

Stream caps (3/session, 20/process by default) are local to each API process,
not distributed abuse prevention. Session deletion/expiry closes an active
stream, and the frontend clears its in-memory run state. Development-preview
streaming was checked; no production buffering/duration guarantee is claimed.

Automated tests cover wrong-owner snapshot/attempt/stream requests, revoked and
expired sessions, malformed/future/wrong-run cursors, event-field injection,
resource caps, disconnect cleanup and commit-during-replay. Real browser
accessibility/viewport testing and production proxy behavior remain separate
acceptance items.

## Phase 6 Reliability Lab boundary

The catalog is public and contains only fixed, fictional text. Run creation
accepts only a sample ID and scenario ID; the server selects the adapter,
workflow, step behavior and bounded retry/time policy. Pydantic forbids extra
fields. No arbitrary step selection, delay, failure code, prompt, resume/job
text, provider setting or AI consent can enter this route. Internal Python-only
test injections remain separate and are not accepted by public REST.

Lab runs are created and read through the cookie-derived anonymous owner.
Creation requires CSRF, existing retry/resume/cancel mutations retain their CSRF
requirements, and missing, foreign and non-Lab detail lookups return the same
not-found response. The catalog text is not parsed, scored, submitted, sent to
OpenAI, or used as live analysis input. One active Lab run per session bounds
the intentionally delayed cancellation scenario. The ordinary worker, lease
fencing, PostgreSQL checkpoints and events remain authoritative; Lab metadata
in JSONB is not treated as retry policy.

| Risk | Required control before enabling the feature |
| --- | --- |
| Cross-owner records or SSE leakage | Ownership check on every query, mutation, export and stream; same 404 for absent/foreign IDs; cross-session integration tests. |
| Malicious uploads | PDF/TXT allowlist, 5 MB default, page/text bounds, temporary cleanup, no file execution or original retention. |
| SSRF and DNS rebinding | Allowlisted provider adapters, HTTP(S) only, resolved-address validation, safe pinned transport, every redirect checked, private/metadata/reserved addresses denied; paste fallback. |
| Prompt injection | Resume/job text treated as data; validated output schemas; no model access to tools, secrets or database. |
| Fabricated claims | Evidence references and bounded correction; flag content for review, never promise factual accuracy. |
| Public AI abuse | Owner/IP limits, bounded input/token budgets, provider timeout and usage caps before external generation. |
| Worker race / duplicate charge | Lease fencing, transactional checkpoints, unique run outputs, explicit at-least-once limitation. |
| Personal information retention | Disclosure, deletion with cascades/cancellation, no raw resume content in event logs. |
| Development docs / headers | Same-origin routing, safe error schemas and no stack trace exposure; assess CSP compatibility before production. |

Rate limiting in the Phase 1 process is a lightweight single-instance guard, not distributed abuse protection. Authentication for private resume use and account recovery is deferred; use supported Clerk/Replit authentication rather than building local credentials.
