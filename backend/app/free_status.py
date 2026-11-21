"""'I'm free' status. It switches itself off FREE_STATUS_MINUTES after it was
turned on. The flag stays stored as-is and readers work out the expiry, so
nothing has to run at the deadline to flip it."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.config import FREE_STATUS_MINUTES


def _utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def free_until(data: dict) -> datetime | None:
    """When the stored free status lapses, or None if the user isn't free.
    Docs written before the expiry existed (no free_until) lapse an hour after
    free_since. With neither field set there's no session, so it counts as off."""
    if not data.get("free_now"):
        return None
    until = data.get("free_until")
    if isinstance(until, datetime):
        return _utc(until)
    since = data.get("free_since")
    if isinstance(since, datetime):
        return _utc(since) + timedelta(minutes=FREE_STATUS_MINUTES)
    return None


def is_free(data: dict, now: datetime | None = None) -> bool:
    until = free_until(data)
    return until is not None and until > (now or datetime.now(timezone.utc))
