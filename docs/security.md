# Security and privacy

## Foundation controls

- Random opaque anonymous sessions, token hashes at rest, expiration and owner-derived API queries.
- HttpOnly, Secure, SameSite=Lax cookies; no localStorage bearer credentials or password system.
- CSRF token bound to the session and mandatory on PATCH/DELETE; reject foreign-origin mutation requests.
- Pydantic validation with explicit field bounds and forbidden extra fields.
- Parameterized SQLAlchemy queries; no browser-supplied owner field.
- Request-size limits, origin checks, limited session-creation rate, safe errors and request IDs.
- Request logging excludes cookies, authorization headers, query strings, request bodies and personal documents.
- No external AI request or resume upload in Phase 1.
- Session deletion removes its persisted preferences and cookie; loss of the cookie means loss of access. Anonymous sessions are not durable cross-device accounts.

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
