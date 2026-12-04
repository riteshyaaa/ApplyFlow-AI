# Security and privacy

## Foundation controls

- Random opaque anonymous sessions, token hashes at rest, expiration and owner-derived API queries.
- HttpOnly, Secure, SameSite=Lax cookies; no localStorage bearer credentials or password system.
- CSRF token bound to the session and mandatory on POST/PATCH/DELETE; reject foreign-origin mutation requests.
- Pydantic validation with explicit field bounds and forbidden extra fields.
- Parameterized SQLAlchemy queries; no browser-supplied owner field.
- Request-size limits, origin checks, limited session-creation rate, safe errors and request IDs.
- Request logging excludes cookies, authorization headers, query strings, request bodies and personal documents.
- No external AI request, URL retrieval or resume upload in Phase 2.
- Session deletion removes preferences, runs, checkpoints, attempts and events; active workers are fenced out. The UI confirmation explicitly describes the deletion. Loss of the cookie means loss of access; anonymous sessions are not cross-device accounts.

## Phase 2 execution controls

- Cookie-derived owner on every workflow query/control; missing and foreign run IDs return the same 404. No owner input field.
- Pydantic forbids arbitrary workflow versions/types, raw document inputs, queue selection and test-injection fields through REST. Only a fixed synthetic fixture is accepted.
- Internal failure controls require **both** APP_ENVIRONMENT=test and WORKFLOW_TEST_CONTROLS=true and are accepted only through trusted Python code. Workers independently recheck these gates. Ordinary development/production requests cannot enable faults.
- Default persistent creation limit: 20 new runs per session/minute and at most 100 retained runs/session, under an owner lock. Idempotent replays bypass new-run quotas. Existing session-creation limiter remains bounded single-process and per observed address.
- Fenced worker writes check lease owner/generation, state, database time and cancellation under row lock. Terminal runs and deleted owners cannot be resurrected.
- Events use fixed safe summaries/markers and classified error messages, never raw exception text, raw request contents, cookies, CSRF values or credentials. Post-commit structured logs include only run ID/event type and safe error class.
- Rate limits are development safeguards, not comprehensive distributed abuse protection. Explicit controls for paid AI budgets, authentication, per-IP mutation throttling and retention cleanup are required before real personal data/providers.

## Risks and later-phase controls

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
