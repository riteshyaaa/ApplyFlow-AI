from backend.app.api.schemas import Foundation


def get_foundation() -> Foundation:
    return Foundation(
        product="ApplyFlow AI",
        tagline="Smarter applications. Transparent automation.",
        phase=6,
        phase_name="Reliability Lab",
        workflow_enabled=True,
        provider_status="OpenAI is configurable through Replit AI Integrations. Check capabilities for current availability; live requests require consent.",
        services=[
            {"name": "Web application", "technology": "React · TypeScript · Vite", "description": "Responsive product shell and typed same-origin API client."},
            {"name": "Application API", "technology": "Python · FastAPI · Pydantic", "description": "Validated endpoints, request IDs, safe errors and owner authorization."},
            {"name": "Persistence", "technology": "PostgreSQL · SQLAlchemy · Alembic", "description": "Durable anonymous sessions and preferences with explicit development migrations."},
            {"name": "Session security", "technology": "Opaque cookies · CSRF protection", "description": "Random per-browser ownership, hashed tokens at rest and secure cookies."},
            {"name": "Durable worker", "technology": "PostgreSQL queue · leases · fencing", "description": "Versioned real-analysis or explicitly synthetic execution, durable checkpoints, bounded retries and interruption recovery."},
            {"name": "Live observability", "technology": "Consistent snapshots · SSE · React Flow", "description": "Owner-authorized event delivery, real step states, attempt inspection, history and client-only historical replay."},
            {"name": "Resume analysis", "technology": "PDF/TXT · evidence · deterministic scoring", "description": "Owned durable inputs, real text extraction, evidence-backed results and explicit live AI or local test processing."},
            {"name": "Productivity", "technology": "Owner-scoped tracker · PostgreSQL", "description": "Partial Phase 5 tracker and material APIs; the user-facing workflow and acceptance checks are not complete."},
            {"name": "Reliability Lab", "technology": "Fictional samples · durable worker", "description": "Named, bounded adapter scenarios run through real PostgreSQL checkpoints, attempts, events and recovery controls."},
        ],
        milestones=[
            {"phase": 0, "title": "Planning & architecture", "status": "documented", "description": "Implementation gates, database design, API contracts and security risks."},
            {"phase": 1, "title": "Foundation", "status": "available", "description": "Real frontend, API, PostgreSQL connectivity and isolated browser sessions."},
            {"phase": 2, "title": "Durable workflow engine", "status": "available", "description": "Deterministic development API with worker leases, checkpoints, retries, cancellation and crash recovery."},
            {"phase": 3, "title": "Resume & job analysis", "status": "available", "description": "PDF/TXT/pasted resume, evidence-backed scoring, explicit provider mode, polling status and basic results."},
            {"phase": 4, "title": "Live execution experience", "status": "available", "description": "Read-only React Flow graph, consistent snapshots, bounded SSE, timeline, inspector, execution history and historical replay."},
            {"phase": 5, "title": "Productivity tools", "status": "planned", "description": "Partial code is present but the tracker UI, required journeys and acceptance verification remain incomplete."},
            {"phase": 6, "title": "Reliability lab", "status": "available", "description": "Verified development lab with fictional samples, bounded deterministic failures and recovery through the real worker."},
            {"phase": 7, "title": "Security & quality", "status": "planned", "description": "Comprehensive authorization, accessibility, privacy and reliability verification."},
            {"phase": 8, "title": "Public deployment", "status": "planned", "description": "Verified public workflow execution and challenge submission."},
        ],
        workflow_steps=[
            {"key": "validate_input", "title": "Validate input", "description": "Check document type, input limits and analysis preferences before work begins.", "phase": 2},
            {"key": "parse_resume", "title": "Parse resume", "description": "Extract candidate information with supporting source evidence.", "phase": 3},
            {"key": "retrieve_job", "title": "Retrieve job description", "description": "Use pasted job text or supported safe URLs; preserve input on retrieval failure.", "phase": 3},
            {"key": "extract_requirements", "title": "Extract requirements", "description": "Identify explicit required/preferred skills, experience and education.", "phase": 3},
            {"key": "analyze_compatibility", "title": "Analyze compatibility", "description": "Compute an explainable evidence-coverage heuristic, not a hiring probability.", "phase": 3},
            {"key": "generate_materials", "title": "Generate materials", "description": "Draft requested application content using only provided candidate evidence.", "phase": 3},
            {"key": "validate_results", "title": "Validate results", "description": "Validate structured output and flag unsupported claims for user review.", "phase": 3},
            {"key": "persist_results", "title": "Persist results", "description": "Commit the final result and completion event transactionally.", "phase": 3},
        ],
        limitations=[
            "Phase 5 productivity work is partial and unverified. Reliability Lab examples use fictional content and deterministic adapters only; they do not call live AI or submit applications.",
            "The reliability lab runs in the current anonymous browser session. Production publishing remains deferred.",
            "Anonymous sessions are browser-specific, expire, and cannot be recovered after their cookie is lost.",
            "Original uploads are not retained; extracted text and results are stored. Explicit live AI consent sends necessary evidence to the configured provider.",
            "The How It Works diagram is static system architecture; each run's live execution graph and history are separate.",
        ],
    )
