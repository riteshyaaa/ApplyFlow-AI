"""Trusted fixture creator for the isolated Phase 4 browser suite."""

from __future__ import annotations

import json
import os
import sys
import uuid
from uuid import UUID

from backend.app.core.config import get_settings
from backend.app.workflows.schemas import RetryPolicy, RunInput, TestInjection
from backend.app.workflows.store import WorkflowStore
from backend.tests.processing_helpers import analysis


def make_store(queue: str) -> WorkflowStore:
    settings = get_settings().model_copy(update={
        "app_environment": "test",
        "workflow_test_controls": True,
        "worker_lease_seconds": 1.0,
        "worker_heartbeat_seconds": 0.1,
        "worker_poll_seconds": 0.02,
    })
    return WorkflowStore(settings=settings, queue_name=queue)


def main() -> None:
    action, *args = sys.argv[1:]
    if action == "create":
        owner_id, queue, kind, scenario, step_key, delay, backoff = args
        store = make_store(queue)
        injection = TestInjection(scenario=scenario, step_key=step_key, delay_seconds=float(delay)) if scenario else None
        if kind == "analysis":
            run, resume_id = analysis(
                (store, UUID(owner_id)),
                provider="deterministic_test",
                job="" if step_key == "job_input" else None,
                injection=injection,
            )
        else:
            run, _ = store.create(
                UUID(owner_id),
                RunInput(
                    idempotency_key="browser-" + uuid.uuid4().hex,
                    configuration=RetryPolicy(
                        max_attempts=3,
                        backoff_base_seconds=float(backoff),
                        max_retry_delay_seconds=5,
                        step_timeout_seconds=30,
                    ),
                ),
                injection=injection,
            )
            resume_id = None
        print(json.dumps({"run_id": str(run.id), "resume_id": str(resume_id) if resume_id else None, "queue": queue}))
        return

    if action == "recover":
        queue = args[0]
        print(json.dumps({"recovered": make_store(queue).recover()}))
        return

    raise SystemExit("expected create or recover")


if __name__ == "__main__":
    main()
