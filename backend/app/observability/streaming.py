import asyncio
import json
import threading
import time
from uuid import UUID

from backend.app.workflows.exceptions import WorkflowConflict
from backend.app.workflows.states import TERMINAL


def parse_cursor(raw, run_id, watermark, cursor_run_id=None):
    value = str(raw if raw is not None else "0")
    if cursor_run_id is not None and cursor_run_id != run_id:
        raise WorkflowConflict("Cursor belongs to another run; refresh the snapshot")
    if ":" in value:
        prefix, value = value.rsplit(":", 1)
        try:
            same_run = UUID(prefix) == run_id
        except ValueError:
            raise ValueError("Invalid cursor") from None
        if not same_run:
            raise WorkflowConflict("Cursor belongs to another run; refresh the snapshot")
    if not value.isascii() or not value.isdigit() or len(value) > 16:
        raise ValueError("Invalid cursor")
    cursor = int(value)
    if cursor > watermark:
        raise WorkflowConflict("Cursor is ahead of the committed event watermark; refresh the snapshot")
    return cursor


class StreamLimits:
    """Per-process limits; no database connection is held by a reservation."""
    def __init__(self):
        self.lock, self.owners, self.tokens = threading.Lock(), {}, {}

    def acquire(self, owner, settings):
        import uuid
        with self.lock:
            if len(self.tokens) >= settings.sse_global_limit or self.owners.get(owner, 0) >= settings.sse_session_limit:
                return None
            token = uuid.uuid4().hex
            self.tokens[token] = owner
            self.owners[owner] = self.owners.get(owner, 0) + 1
            return token

    def release(self, token):
        with self.lock:
            owner = self.tokens.pop(token, None)
            if owner is not None:
                self.owners[owner] -= 1
                if self.owners[owner] == 0:
                    del self.owners[owner]


def close_message(reason):
    return "event: stream_closed\ndata: " + json.dumps({"reason": reason}) + "\n\n"


async def stream_events(request, store, owner, run_id, cursor, limits, reservation):
    settings = store.settings
    start = heartbeat = time.monotonic()
    try:
        yield ": connected\nretry: 3000\n\n"
        while not await request.is_disconnected():
            try:
                page, status = await asyncio.to_thread(store.observed_history, owner, run_id, cursor, settings.sse_batch_size, None, require_session=True)
            except (LookupError, PermissionError):
                yield close_message("authorization_revoked")
                return
            except Exception as error:
                import logging
                logging.getLogger("applyflow").error("stream_failed", extra={"error_type": type(error).__name__})
                yield close_message("resynchronize")
                return
            for event in page.items:
                yield f"id: {run_id}:{event.sequence_number}\nevent: workflow_event\ndata: {event.model_dump_json()}\n\n"
                cursor = event.sequence_number
            if status in TERMINAL and cursor >= page.watermark:
                yield close_message("terminal")
                return
            now = time.monotonic()
            if now - start >= settings.sse_max_age_seconds:
                yield close_message("reconnect")
                return
            if now - heartbeat >= settings.sse_heartbeat_seconds:
                yield ": heartbeat\n\n"
                heartbeat = now
            await asyncio.sleep(0 if page.has_more else settings.sse_poll_seconds)
    finally:
        limits.release(reservation)
