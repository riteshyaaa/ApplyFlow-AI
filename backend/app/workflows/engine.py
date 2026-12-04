import asyncio
import logging
import time

from backend.app.workflows.adapters import DeterministicDevelopmentAdapter, ProcessingAdapter
from backend.app.workflows.exceptions import CancellationRequested, OwnershipLost
from backend.app.workflows.retries import classify
from backend.app.workflows.store import WorkflowStore

logger = logging.getLogger("applyflow")


class WorkflowEngine:
    def __init__(self, store: WorkflowStore, adapter: ProcessingAdapter | None = None):
        if store.settings.worker_heartbeat_seconds >= store.settings.worker_lease_seconds / 2:
            raise ValueError("Heartbeat interval must be less than half the lease duration")
        self.store = store
        self.adapter = adapter

    async def process(self, lease, shutdown: asyncio.Event | None = None):
        shutdown = shutdown or asyncio.Event()
        control = asyncio.Event()
        cause = {"value": "lost"}

        async def renew():
            while True:
                await asyncio.sleep(self.store.settings.worker_heartbeat_seconds)
                try:
                    await asyncio.to_thread(self.store.heartbeat, lease)
                except CancellationRequested:
                    cause["value"] = "cancel"
                    control.set()
                    return
                except Exception as error:
                    # Fail closed on a database outage; do not continue producing
                    # unfenced side effects while lease renewal is uncertain.
                    logger.warning("worker_heartbeat_stopped", extra={"error_type": type(error).__name__})
                    control.set()
                    return

        heartbeat = asyncio.create_task(renew())
        try:
            while not control.is_set():
                if shutdown.is_set():
                    await asyncio.to_thread(self.store.interrupt_owned, lease)
                    return
                try:
                    context = await asyncio.to_thread(self.store.start_step, lease)
                except ValueError:
                    await asyncio.to_thread(self.store.fail_configuration, lease)
                    return
                started = time.monotonic()
                from backend.app.workflows.adapter_registry import adapter_for
                adapter = self.adapter or adapter_for(context.workflow_type, self.store)
                operation = asyncio.create_task(adapter.execute(context))
                canceled = asyncio.create_task(control.wait())
                stopped = asyncio.create_task(shutdown.wait())
                try:
                    done, _ = await asyncio.wait({operation, canceled, stopped}, timeout=context.policy.step_timeout_seconds, return_when=asyncio.FIRST_COMPLETED)
                    if stopped in done:
                        await asyncio.to_thread(self.store.interrupt_owned, lease)
                        return
                    if canceled in done:
                        if cause["value"] == "cancel":
                            await asyncio.to_thread(self.store.cancel_owned, lease)
                        return
                    if operation not in done:
                        raise TimeoutError()
                    result = operation.result()
                    duration = max(0, int((time.monotonic() - started) * 1000))
                    complete = await asyncio.to_thread(self.store.complete_step, lease, context, result, duration)
                    if complete:
                        return
                except (CancellationRequested, OwnershipLost):
                    raise
                except Exception as error:
                    duration = max(0, int((time.monotonic() - started) * 1000))
                    await asyncio.to_thread(self.store.fail_step, lease, context, classify(error), duration)
                    return  # Persisted retry relinquishes the worker slot.
                finally:
                    for task in (operation, canceled, stopped):
                        if not task.done():
                            task.cancel()
                    await asyncio.gather(operation, canceled, stopped, return_exceptions=True)
            if cause["value"] == "cancel":
                await asyncio.to_thread(self.store.cancel_owned, lease)
        except CancellationRequested:
            try:
                await asyncio.to_thread(self.store.cancel_owned, lease)
            except OwnershipLost:
                pass
        except OwnershipLost:
            pass  # A newer owner, deletion or terminal outcome already won.
        finally:
            heartbeat.cancel()
            await asyncio.gather(heartbeat, return_exceptions=True)
