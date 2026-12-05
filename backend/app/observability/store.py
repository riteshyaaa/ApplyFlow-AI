from sqlalchemy import case, func, select

from backend.app.database.models import AnonymousSession
from backend.app.database.processing_models import AnalysisJob, ResumeRecord
from backend.app.database.workflow_models import StepAttempt, WorkflowEvent, WorkflowRun, WorkflowStep
from backend.app.observability.projection import definition_for, project_event, safe_outputs
from backend.app.observability.schemas import AttemptItem, AttemptPage, ExecutionTiming, ObservedHistory, ObservedStep, RunSummary, SummaryPage, WorkflowSnapshot
from backend.app.services.sessions import find_session
from backend.app.workflows.exceptions import WorkflowConflict
from backend.app.workflows.repository import database_now, ordered_steps
from backend.app.workflows.schemas import AttemptView, RetryPolicy, RunView
from backend.app.workflows.states import TERMINAL


def identity(run):
    data = run.input_data or {}
    job = data.get("job", {})
    return (data.get("provider", "unknown") if run.workflow_type == "resume_analysis" else "synthetic_development",
            job.get("title"), job.get("company"))


class ObservationOperations:
    def snapshot(self, owner_id, run_id):
        with self.transaction() as db:
            # Every writer locks this row first. Keep the lock until all related
            # steps/attempts and the watermark have been read, then release it.
            run = self.owned(db, owner_id, run_id, lock=True)
            rows, now = ordered_steps(db, run_id), database_now(db)
            supported, definition = definition_for(run, rows)
            mode, title, company = identity(run)
            resume = db.get(ResumeRecord, run.input_data.get("resume_id")) if run.workflow_type == "resume_analysis" else None
            inputs = {"resume_source": resume.source_type, "resume_characters": len(resume.extracted_text)} if resume and resume.owner_id == owner_id else {}
            job_row = db.scalar(select(AnalysisJob).where(AnalysisJob.run_id == run_id)) if run.workflow_type == "resume_analysis" else None
            job_source = "manual_paste" if job_row and job_row.continuation_key else "pasted" if run.input_data.get("job", {}).get("description") else "supported_url"
            if run.workflow_type == "resume_analysis":
                inputs.update({"selected_materials_count": len(run.input_data.get("materials", []))})
            steps = []
            for step in rows:
                attempts = list(db.scalars(select(StepAttempt).where(StepAttempt.step_id == step.id).order_by(StepAttempt.attempt_number.desc()).limit(50)))
                if run.workflow_type != "resume_analysis":
                    step_inputs = {"fixture": "Synthetic development markers; no documents or AI"}
                elif step.step_key in {"validate_input", "parse_resume"}:
                    step_inputs = {k: v for k, v in inputs.items() if k.startswith("resume_")}
                elif step.step_key in {"retrieve_job", "extract_requirements"}:
                    step_inputs = {"job_source": job_source}
                else:
                    step_inputs = {"selected_materials_count": len(run.input_data.get("materials", [])), "selected_material_types": ", ".join(run.input_data.get("materials", []))}
                steps.append(ObservedStep(
                    **{key: getattr(step, key) for key in ("id", "step_key", "step_order", "status", "attempt_count", "cycle_attempt_count", "started_at", "completed_at", "duration_ms", "error_code", "error_message")},
                    checkpoint_available=step.checkpoint_data is not None,
                    safe_inputs=step_inputs,
                    safe_outputs=safe_outputs(step),
                    attempts=[AttemptView.model_validate(a) for a in reversed(attempts)], attempts_truncated=step.attempt_count > 50))
            active, interrupted, unmeasured = db.execute(select(
                func.coalesce(func.sum(case((StepAttempt.status != "INTERRUPTED", StepAttempt.duration_ms), else_=0)), 0),
                func.coalesce(func.sum(case((StepAttempt.status == "INTERRUPTED", StepAttempt.duration_ms), else_=0)), 0),
                func.sum(case((StepAttempt.duration_ms.is_(None), 1), else_=0)),
            ).join_from(StepAttempt, WorkflowStep, WorkflowStep.id == StepAttempt.step_id).where(WorkflowStep.run_id == run_id)).one()
            transitions = select(WorkflowEvent.created_at.label("at"), WorkflowEvent.event_data["status"].astext.label("state"),
                func.lead(WorkflowEvent.created_at).over(order_by=WorkflowEvent.sequence_number).label("until")).where(
                WorkflowEvent.run_id == run_id,
                WorkflowEvent.event_type.in_(["workflow.created", "workflow.queued", "workflow.started", "workflow.retry_scheduled", "workflow.waiting_for_input", "workflow.resumed", "workflow.interrupted", "workflow.completed", "workflow.failed", "workflow.canceled"])).subquery()
            end = run.completed_at or now
            waits = db.execute(select(*[func.coalesce(func.sum(case((transitions.c.state == state,
                func.extract("epoch", func.coalesce(transitions.c.until, end) - transitions.c.at) * 1000), else_=0)), 0) for state in ("RETRYING", "WAITING_FOR_INPUT")])).one()
            slowest = max((s for s in rows if s.status == "SUCCEEDED" and s.duration_ms is not None), key=lambda s: s.duration_ms, default=None)
            current = next((s.step_key for s in rows if s.status in {"RUNNING", "RETRYING", "FAILED"}), next((s.step_key for s in rows if s.status == "PENDING"), None))
            return WorkflowSnapshot(
                run=RunView.model_validate(run).model_copy(update={"final_result": None}), workflow_mode=mode, job_title=title, company=company,
                server_time=now, last_event_sequence=run.last_event_sequence, definition_supported=supported, definition=definition,
                steps=steps, completed_steps=sum(s.status == "SUCCEEDED" for s in rows), total_steps=len(rows),
                retry_count=sum(max(0, s.attempt_count - 1) for s in rows), current_step_key=current,
                policy=RetryPolicy.model_validate({k: v for k, v in run.configuration.items() if not k.startswith("_")}),
                waiting_reason=run.error_message if run.status == "WAITING_FOR_INPUT" else None,
                timing=ExecutionTiming(wall_clock_ms=max(0, int((end - run.created_at).total_seconds() * 1000)),
                    initial_queue_ms=max(0, int(((run.started_at or end) - run.created_at).total_seconds() * 1000)),
                    active_attempt_ms=int(active), interrupted_elapsed_ms=int(interrupted), unmeasured_attempt_count=int(unmeasured or 0),
                    retry_wait_ms=max(0, int(waits[0])), user_input_wait_ms=max(0, int(waits[1])),
                    slowest_step_key=slowest.step_key if slowest else None),
                can_retry=run.status == "FAILED", can_resume=run.status in {"INTERRUPTED", "WAITING_FOR_INPUT"} and run.error_code != "JOB_INPUT_REQUIRED",
                can_cancel=run.status not in TERMINAL and not run.cancellation_requested,
                results_available=run.status == "COMPLETED" and run.workflow_type == "resume_analysis")

    def observed_history(self, owner_id, run_id, cursor=0, limit=100, through=None, *, require_session=False):
        with self.transaction() as db:
            if require_session:
                session = db.get(AnonymousSession, owner_id)
                if session is None or session.expires_at <= database_now(db):
                    raise PermissionError()
            run = self.owned(db, owner_id, run_id)
            watermark = run.last_event_sequence
            if cursor > watermark or (through is not None and through > watermark):
                raise WorkflowConflict("Cursor is ahead of the committed event watermark; refresh the snapshot")
            upper = min(through, watermark) if through is not None else watermark
            rows = list(db.scalars(select(WorkflowEvent).where(WorkflowEvent.run_id == run_id, WorkflowEvent.sequence_number > cursor,
                WorkflowEvent.sequence_number <= upper).order_by(WorkflowEvent.sequence_number).limit(limit + 1)))
            more = len(rows) > limit
            rows = rows[:limit]
            return ObservedHistory(items=[project_event(row) for row in rows], next_cursor=rows[-1].sequence_number if rows else cursor, has_more=more, watermark=watermark), run.status

    def prepare_stream(self, token, run_id, raw_cursor, cursor_run_id=None):
        from backend.app.observability.streaming import parse_cursor
        with self.transaction() as db:
            session = find_session(db, token)
            if session is None:
                raise PermissionError()
            run = self.owned(db, session.id, run_id)
            cursor = parse_cursor(raw_cursor, run_id, run.last_event_sequence, cursor_run_id)
            return session.id, cursor

    def attempt_page(self, owner_id, run_id, step_key=None, limit=50, offset=0):
        with self.transaction() as db:
            self.owned(db, owner_id, run_id)
            query = select(StepAttempt, WorkflowStep.step_key).join(WorkflowStep, StepAttempt.step_id == WorkflowStep.id).where(WorkflowStep.run_id == run_id)
            if step_key:
                query = query.where(WorkflowStep.step_key == step_key)
            total = db.scalar(select(func.count()).select_from(query.subquery()))
            rows = db.execute(query.order_by(WorkflowStep.step_order, StepAttempt.attempt_number).limit(limit).offset(offset))
            return AttemptPage(items=[AttemptItem(**AttemptView.model_validate(a).model_dump(), step_key=key) for a, key in rows], total=total, limit=limit, offset=offset)

    def run_summaries(self, owner_id, limit=20, offset=0, status=None):
        with self.transaction() as db:
            query = select(WorkflowRun).where(WorkflowRun.owner_id == owner_id)
            if status:
                query = query.where(WorkflowRun.status == status)
            total = db.scalar(select(func.count()).select_from(query.subquery()))
            rows = list(db.scalars(query.order_by(WorkflowRun.created_at.desc(), WorkflowRun.id).limit(limit).offset(offset)))
            counts = {r[0]: r[1:] for r in db.execute(select(WorkflowStep.run_id, func.count(), func.sum(case((WorkflowStep.status == "SUCCEEDED", 1), else_=0)),
                func.sum(func.greatest(WorkflowStep.attempt_count - 1, 0))).where(WorkflowStep.run_id.in_([r.id for r in rows])).group_by(WorkflowStep.run_id))}
            items = []
            for run in rows:
                mode, title, company = identity(run)
                count, complete, retries = counts.get(run.id, (0, 0, 0))
                items.append(RunSummary(run_id=run.id, workflow_type=run.workflow_type, workflow_version=run.workflow_version,
                    workflow_mode=mode, job_title=title, company=company, status=run.status, created_at=run.created_at, completed_at=run.completed_at,
                    duration_ms=max(0, int((run.completed_at - run.created_at).total_seconds() * 1000)) if run.completed_at else None,
                    completed_steps=complete, total_steps=count, retry_count=retries))
            return SummaryPage(items=items, total=total, limit=limit, offset=offset)
