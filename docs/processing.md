# Phase 3 — evidence-based processing

## Scope and architecture

The Phase 2 orchestration core remains responsible for ownership, leases,
heartbeat, deadlines, attempts, retry timing, cancellation, interruption recovery
and atomic commits. `adapter_registry` dispatches version 1
`deterministic_development` to the original synthetic adapter and
`resume_analysis` to `ResumeAnalysisAdapter`. Their checkpoint adapter labels
and final-result shapes differ; never interpret synthetic markers as analysis.

The real adapter executes the same eight step keys: validate input, parse resume,
retrieve job, extract requirements, calculate compatibility, generate selected
materials, validate results and persist results. No file, network or AI operation
holds a database transaction open.

## Documents and durable inputs

PDF/TXT uploads are bounded to 5 MB by default; multipart overhead has a separate
bounded allowance. Extensions and actual content are checked, not trusted MIME
headers. TXT requires UTF-8. PDF magic, structural parsing, encryption, page count,
text bounds and extractability are checked with pypdf in a subprocess with CPU,
address-space and wall-clock limits. Defaults: 30 pages, 50,000 extracted
characters, eight seconds. Empty/image-only/too-short documents explain how to
paste text; there is no OCR. No scripts or macros are executed.

The parser receives bytes through a private pipe. Upload spools are closed in a
finally block. No original PDF/TXT bytes or original filenames are persisted.
Only cleaned extracted text, source type and warnings are stored in PostgreSQL.
Pasted text follows the same cleaning and best-effort contact redaction. Redaction
is not a PII-removal guarantee; names and indirect identifiers can remain.
Extraction normalizes text, so evidence offsets address **stored cleaned text**,
not PDF byte positions or visual page coordinates.

Resume and analysis-job rows commit before queuing/worker processing. Resume
parsing never relies on an expired temporary upload. Candidate profiles, job
requirements and materials are versioned JSON with forbidden unknown fields,
bounded collections and length checks. Evidence has a stable source-prefixed
ID, exact quote, offsets and source section. Claims link to existing evidence.
Resume/job evidence is checked against the actual persisted source; AI cannot
invent an evidence ID or quote. Years are not inferred from dates or projects.

## Job descriptions, URL retrieval and continuation

Pasted job text is preferred (40–40,000 characters). A small HTTPS-only adapter
supports these **exact** provider-controlled hosts:
`boards.greenhouse.io`, `job-boards.greenhouse.io`, `jobs.lever.co`.
No credentials, arbitrary ports, user-controlled subdomains or other schemes.
DNS must resolve exclusively to globally routable addresses on every hop.
Every redirect is revalidated; three redirects maximum. Connect/read deadlines,
a 1 MB decompressed-body limit and text/HTML content-type checks apply.
Scripts/styles are excluded. No login, browser automation or JavaScript rendering.

This is deliberately not a general-purpose scraper. DNS checking is not socket
address pinning: exact trusted-provider hosts constrain rebinding exposure, but
there is still a DNS check/connect gap. Expanding to arbitrary hosts requires a
pinned/controlled egress implementation, not just expanding URL validation.
HTML extraction is intentionally basic and may include navigation text.

Unavailable, restricted, unsafe or unusable retrieval becomes
WAITING_FOR_INPUT / JOB_INPUT_REQUIRED. POST provide-input supplies bounded
manual text under the owner's cookie/CSRF and a continuation idempotency key.
The same key/body replays; changed text conflicts. Completed dependent job steps
prevent replacement. The original run-creation fingerprint stays immutable.
Resume checkpoints and attempt histories remain unchanged; only incomplete job
work is requeued. Generic resume cannot bypass this missing-input requirement.

## Providers, consent, costs and retry

`AIProvider` separates resume extraction, requirement extraction and material
generation. Explicit provider modes:

- `openai`: live requests through Replit AI Integrations, using
  `AI_INTEGRATIONS_OPENAI_BASE_URL` and `AI_INTEGRATIONS_OPENAI_API_KEY` from the
  environment, never browser code or logs. Default model: `gpt-5.4-mini`;
  configurable with `AI_MODEL`. No raw credentials are returned by capabilities.
- `deterministic_test`: clearly labeled local rule-based extraction and template
  materials. The parser, evidence validation, scoring, database and engine are
  real; wording is not AI-written. It is never silently substituted for live AI.

Live mode requires explicit consent. Missing credentials fail clearly. Live
provider use incurs Replit AI Integrations usage; token counts are measured, not
converted to an unverified dollar estimate. Resume extraction, job extraction
and material generation are the three possible paid operations. Scoring and
validation do not call AI. Unselected materials generate no separate calls.
Screening answers are conservative user-input placeholders, never invented
personal preferences or authorization; no paid call is needed for that placeholder.

SDK retries are disabled. Timeouts/connection failures/429/5xx are classified for
the engine's persisted retry policy and Retry-After handling; 400/401/etc fail
without automatic retry. Structured output is Pydantic validated. Invalid
structure or evidence permits at most one correction through a new durable
step attempt, not a hidden inner loop. Earlier successful checkpoints remain.
User-facing errors never contain raw provider responses.

A fenced provider-call reservation commits **before** the request and counts
against the six-call default budget, including ambiguous calls after a crash.
Safe records retain provider/model/operation, lifetime attempt, timing, status,
tokens and classified errors. No prompts or raw responses are saved in events.
SDK success means a technically valid response, not guaranteed factual accuracy.
Cancelled calls are not recorded as successful; after ownership loss their
reservation can remain REQUESTED/uncertain. A remote operation may finish despite
cancellation. Database results are atomic; external AI is **at least once**, not
exactly once or exactly-once billed.

## Deterministic compatibility

AI may structure evidence, but only code calculates scores. This makes scores
reproducible and prevents an instruction in a job description assigning a score.

Base category weights:
required skills 0.50, preferred skills 0.20, professional experience 0.20,
education 0.10. Categories with no applicable requirement are excluded and the
remaining weights normalized. Within a category:

`coverage = (supported + 0.5 × partially_supported) / unique_requirements`

`final = round(sum(100 × coverage × normalized_weight), 2)`

Equivalent category/text duplicates do not inflate the score. Explicit skills
require evidence. PostgreSQL/MySQL/SQLite can partially support generic SQL, not
the reverse. There is no broad technology-equivalence engine. Professional
years require explicit professional/industry/employment wording; academic
projects do not establish professional years. Degree comparisons are conservative,
not global credential equivalency. Missing evidence is **unverified**, not proof
of inability. An explicit lower professional duration can be not_satisfied.
Eligibility is separately unverified and never scored as automatically satisfied.
No usable weighted requirements produces `insufficient_information` and a null
score, not an invented 0, 50 or 100.

The controlled fixture has category scores 100/0/100/100 and score 80.
Result validation recalculates and compares the entire compatibility object.
This is a **resume-evidence compatibility heuristic**, not an actual ATS score,
hiring probability or factual-accuracy guarantee.

## Materials and prompt boundaries

Only requested summary, cover letter, screening placeholders, resume
recommendations and interview questions are returned. Materials have bounded
content, evidence-linked claims, warnings and server-authored provider metadata.
Invalid references and unsupported numerical claims fail validation. Candidate
summaries/letters reject unevidenced known technologies and personal-eligibility
assertions. Claim-free prose and uncertain content require human review; these
checks are not a complete natural-language truth detector.

Resume/job text is serialized as untrusted data separate from system instructions.
The model receives no tools, shell, database access, credentials or external
retrieval capability. Strict schema/evidence validation, deterministic scoring,
owner isolation, fixed event payloads and escaped React rendering are additional
boundaries; the prompt alone is not the security boundary. Protected attributes,
work authorization, salary and availability must not be inferred.

## Storage and deletion

Migration `0003_processing` adds `af_resumes`, `af_analysis_jobs`,
`af_analysis_results`, `af_generated_materials`, `af_provider_calls`.
Run/result uniqueness and run/material-type uniqueness prevent duplicate output.
Source text and private checkpoints remain owner-scoped; the final result,
materials, final checkpoint, state and event commit under the same lease fence.
Readiness includes all new tables.

Deleting a resume also deletes its linked runs, checkpoints, attempts, events,
materials, provider records and results. Session deletion cascades all owned
data and fences late workers; the frontend clears all private query caches.
There is no original-file retention. There is currently **no automated retention
purge or account recovery**; expired/lost cookies do not imply physical deletion.
Provider-side retention is governed by that service, not local deletion.
Do not promise regulatory erasure or production-grade private-data hosting.

## Configurable bounds

Pydantic settings use uppercase environment names, bounded further by hard schema
ceilings:

| Setting | Default |
| --- | --- |
| MAX_UPLOAD_BYTES | 5,242,880 |
| MAX_RESUME_PAGES / MAX_RESUME_CHARACTERS | 30 / 50,000 |
| MAX_JOB_CHARACTERS / MAX_SCREENING_QUESTIONS | 40,000 / 10 |
| MAX_MATERIAL_CHARACTERS | 6,000 |
| MAX_AI_CALLS_PER_RUN | 6 |
| MAX_CONCURRENT_ANALYSES | 2 |
| AI_REQUEST_TIMEOUT_SECONDS | 35 |
| AI_MODEL | gpt-5.4-mini |
| JOB_CONNECT_TIMEOUT_SECONDS / JOB_READ_TIMEOUT_SECONDS | 3 / 8 |
| JOB_MAX_REDIRECTS / JOB_MAX_RESPONSE_BYTES | 3 / 1,048,576 |

Model output is bounded to 8,192 completion tokens and 65,536 response characters.
Run policy bounds attempts (default three), operation timeout (analysis default
60 seconds, maximum 60), retry delay and maximum eight steps. Manual retry is
explicit; the run-wide paid-call budget never silently resets. Per-owner retained
run and creation limits remain active. Anonymous cookies and per-owner caps are
not comprehensive public paid-AI abuse prevention.

## Frontend and remaining limitations

New Analysis uses real uploads or pasted text, consent, selected materials,
validation and stable creation keys. Real status/step snapshots are polled; no
SSE or execution graph. Results show evidence, weights, warnings and provider mode.
Copy and local draft editing do not claim server persistence; refreshing restores
the original result. Recent analysis links are not the future history product.

No OCR, arbitrary job scraper, robust semantic ontology, general factual
verification, saved material edits, tracker, exports, public failure lab or
production deployment. Very long valid documents can exceed the live model
output budget and fail safely. A crash/network failure after resume creation can
leave an unused resume until deletion. Browser network loss before receiving a
resume ID can create a duplicate resume on retry; run creation itself is
idempotent. Production authentication, retention cleanup, distributed abuse
controls, operational supervision and egress hardening remain review items.
