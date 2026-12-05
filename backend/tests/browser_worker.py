"""Isolated analysis worker used to exercise the manual job-input browser path."""

from __future__ import annotations

import argparse
import asyncio
import signal
from uuid import uuid4

from backend.app.core.middleware import configure_logging
from backend.app.processing.adapter import ResumeAnalysisAdapter
from backend.app.workflows.engine import WorkflowEngine
from backend.app.workflows.exceptions import StepFailure
from backend.app.workflows.store import WorkflowStore


async def unavailable_job_fetcher(_url, _settings):
    raise StepFailure("JOB_INPUT_REQUIRED")


async def run(queue: str) -> None:
    configure_logging()
    store = WorkflowStore(queue_name=queue)
    adapter = ResumeAnalysisAdapter(store, job_fetcher=unavailable_job_fetcher)
    engine = WorkflowEngine(store, adapter)
    shutdown = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, shutdown.set)
    worker_id = f"browser-fixture-{uuid4()}"
    while not shutdown.is_set():
        await asyncio.to_thread(store.recover)
        lease = await asyncio.to_thread(store.claim, worker_id)
        if lease:
            await engine.process(lease, shutdown)
            continue
        try:
            await asyncio.wait_for(shutdown.wait(), timeout=store.settings.worker_poll_seconds)
        except TimeoutError:
            pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--queue", required=True)
    asyncio.run(run(parser.parse_args().queue))
