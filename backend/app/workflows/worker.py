"""Standalone worker: python -m backend.app.workflows.worker.

The managed console workflow supervises development. No HTTP request or
FastAPI BackgroundTasks owns execution. SIGTERM/SIGINT interrupt cooperatively;
SIGKILL is recovered via the database lease.
"""
import argparse
import asyncio
import logging
import signal
import uuid

from backend.app.core.middleware import configure_logging
from backend.app.workflows.engine import WorkflowEngine
from backend.app.workflows.store import WorkflowStore

logger = logging.getLogger("applyflow")


async def run_worker(queue=None, *, once=False):
    configure_logging()
    store = WorkflowStore(queue_name=queue)
    # Cold SDK imports are synchronous. Load supported adapters before claiming
    # any lease so startup cannot block its first heartbeat and consume an attempt.
    from backend.app.workflows.adapter_registry import adapter_for
    from backend.app.workflows.definitions import ANALYSIS_WORKFLOW, DEVELOPMENT_WORKFLOW
    for definition in (DEVELOPMENT_WORKFLOW, ANALYSIS_WORKFLOW):
        adapter_for(definition.workflow_type, store)
    engine = WorkflowEngine(store)
    worker_id = f"worker-{uuid.uuid4()}"
    shutdown = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, shutdown.set)
    logger.info("worker_started")
    while not shutdown.is_set():
        try:
            await asyncio.to_thread(store.recover)
            lease = await asyncio.to_thread(store.claim, worker_id)
            if lease is not None:
                await engine.process(lease, shutdown)
                if once:
                    return
                continue
        except Exception as error:
            # Preserve leases/checkpoints on infrastructure errors. Recovery
            # handles abandoned ownership, rather than guessing a success.
            logger.error("worker_cycle_failed", extra={"error_type": type(error).__name__})
        if once:
            return
        try:
            await asyncio.wait_for(shutdown.wait(), timeout=store.settings.worker_poll_seconds)
        except TimeoutError:
            pass
    logger.info("worker_stopped")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="ApplyFlow deterministic development workflow worker")
    parser.add_argument("--queue", help="Isolated queue name; defaults to configured workflow queue")
    parser.add_argument("--once", action="store_true", help="Run a single claim cycle, then exit")
    args = parser.parse_args()
    asyncio.run(run_worker(args.queue, once=args.once))
