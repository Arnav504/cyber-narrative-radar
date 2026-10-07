"""Durable post timestamps for the dashboard collected-at line."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Post


def format_utc_timestamp(value: datetime | None) -> str | None:
    """ISO-8601 UTC timestamp with a Z suffix, or None."""
    if value is None:
        return None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        value = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def newest_post_published_at(db: Session) -> datetime | None:
    """Latest ``posts.published_at``, which survives an API process restart."""
    value = db.scalar(select(func.max(Post.published_at)))
    if value is None or isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
