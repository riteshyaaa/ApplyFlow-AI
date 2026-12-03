import hashlib
import secrets
import threading
import time
from collections import OrderedDict, deque
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import Settings
from backend.app.database.models import AnonymousSession, utcnow


class SessionCreationLimiter:
    """Single-process, bounded-memory guard; not distributed rate limiting."""

    def __init__(self):
        self._entries = OrderedDict()
        self._lock = threading.Lock()

    def allow(self, address: str, limit: int) -> bool:
        now = time.monotonic()
        key = hashlib.sha256(address.encode()).hexdigest()
        with self._lock:
            attempts = self._entries.pop(key, deque())
            while attempts and attempts[0] <= now - 3600:
                attempts.popleft()
            allowed = len(attempts) < limit
            if allowed:
                attempts.append(now)
            self._entries[key] = attempts
            while len(self._entries) > 2048:
                self._entries.popitem(last=False)
            return allowed


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def find_session(db: Session, token: str | None) -> AnonymousSession | None:
    if not token or len(token) > 128:
        return None
    return db.scalar(select(AnonymousSession).where(
        AnonymousSession.token_hash == token_digest(token),
        AnonymousSession.expires_at > utcnow(),
    ))


def create_session(db: Session, settings: Settings) -> tuple[AnonymousSession, str]:
    token = secrets.token_urlsafe(32)
    row = AnonymousSession(
        token_hash=token_digest(token),
        csrf_token=secrets.token_urlsafe(32),
        expires_at=utcnow() + timedelta(days=settings.session_days),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row, token


def require_csrf(row: AnonymousSession | None, supplied: str | None):
    if row is None:
        raise HTTPException(401, detail={"code": "SESSION_REQUIRED", "message": "Your session has expired. Reload to establish a new session."})
    if not supplied or not secrets.compare_digest(row.csrf_token, supplied):
        raise HTTPException(403, detail={"code": "CSRF_REJECTED", "message": "Refresh the page and try again."})
