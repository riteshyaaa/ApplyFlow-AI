from backend.app.api.schemas import Foundation


def get_foundation() -> Foundation:
    return Foundation(
        product="ApplyFlow AI",
        tagline="Smarter applications. Transparent automation.",
        phase=5,
        phase_name="Productivity and application tracking",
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
            {"name": "Productivity", "technology": "Owner-scoped tracker · PostgreSQL", "description": "Persistent opportunities, status history, follow-ups, dashboard metrics, material versions and safe exports."},
        ],
        milestones=[
            {"phase": 0, "title": "Planning & architecture", "status": "documented", "description": "Implementation gates, database design, API contracts and security risks."},
            {"phase": 1, "title": "Foundation", "status": "available", "description": "Real frontend, API, PostgreSQL connectivity and isolated browser sessions."},
            {"phase": 2, "title": "Durable workflow engine", "status": "available", "description": "Deterministic development API with worker leases, checkpoints, retries, cancellation and crash recovery."},
            {"phase": 3, "title": "Resume & job analysis", "status": "available", "description": "PDF/TXT/pasted resume, evidence-backed scoring, explicit provider mode, polling status and basic results."},
            {"phase": 4, "title": "Live execution experience", "status": "available", "description": "Read-only React Flow graph, consistent snapshots, bounded SSE, timeline, inspector, execution history and historical replay."},
            {"phase": 5, "title": "Productivity tools", "status": "available", "description": "Persistent owner-scoped application tracking, real-data dashboard, material edits, safe exports and privacy onboarding."},
            {"phase": 6, "title": "Reliability lab", "status": "planned", "description": "Isolated sample runs with deterministic failure and recovery scenarios."},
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
            "Application tracking remains private to the current anonymous browser session. No applications are submitted automatically. The public reliability lab and public publishing remain unavailable.",
            "Anonymous sessions are browser-specific, expire, and cannot be recovered after their cookie is lost.",
            "Original uploads are not retained; extracted text and results are stored. Explicit live AI consent sends necessary evidence to the configured provider.",
            "The How It Works diagram is static system architecture; each run's live execution graph and history are separate.",
        ],
    )
