import asyncio
import os
import subprocess
import sys
import threading
import time

from backend.app.workflows.engine import WorkflowEngine
from backend.app.workflows.states import TERMINAL


def wait_until(predicate, timeout=8):
    deadline = time.monotonic() + timeout
    signal = threading.Event()
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        signal.wait(min(0.02, max(0, deadline - time.monotonic())))
    raise AssertionError("Bounded condition wait timed out")


def drain(store, owner_id, run_id, timeout=8):
    async def execute():
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            store.recover()
            run = store.get(owner_id, run_id)
            if run.status in TERMINAL or run.status == "WAITING_FOR_INPUT":
                return run
            lease = store.claim("test-drain-worker")
            if lease:
                await WorkflowEngine(store).process(lease)
            else:
                await asyncio.sleep(0.01)
        raise AssertionError("Workflow did not settle within deadline")
    return asyncio.run(execute())


def start_worker(store, *, once=False):
    # Inherit managed credentials without inspecting or logging them.
    env = dict(os.environ)
    env.update({
        "APP_ENVIRONMENT": "test", "WORKFLOW_TEST_CONTROLS": "true",
        "WORKER_LEASE_SECONDS": str(store.settings.worker_lease_seconds),
        "WORKER_HEARTBEAT_SECONDS": str(store.settings.worker_heartbeat_seconds),
        "WORKER_POLL_SECONDS": "0.02",
    })
    return subprocess.Popen(
        [sys.executable, "-m", "backend.app.workflows.worker", "--queue", store.queue_name, *(["--once"] if once else [])],
        env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def stop_worker(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=2)
