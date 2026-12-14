"""Idempotent watchlist organization rows for an empty or restarted database.

Live ingest tags posts with ``ORG_ALIASES`` but historically never inserted
``Organization`` rows. On hosts with an ephemeral SQLite file, startup then
sees alerts that name Microsoft or CISA while ``GET /api/organizations`` is
empty. This module inserts only the missing canonical watchlist rows.
"""

from __future__ import annotations

import hashlib
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Organization

_SLUG_RE = re.compile(r"[^a-z0-9]+")


def alias_catalog() -> dict[str, str]:
    """Distinct canonical organization name -> sector from RSS aliases.

    The first sector wins when several aliases share a canonical name
    (for example ``meta`` and ``facebook``).
    """
    # Imported lazily so startup and ingest can share one catalog without
    # a circular import while ``ingest_rss`` is still loading.
    from app.tasks.ingest_rss import ORG_ALIASES

    catalog: dict[str, str] = {}
    for _alias, (name, sector) in ORG_ALIASES.items():
        canonical = (name or "").strip()
        if not canonical or canonical in catalog:
            continue
        catalog[canonical] = (sector or "").strip() or "Unknown"
    return catalog


def _organization_id(name: str, taken: set[str]) -> str:
    """Stable primary key derived from the organization name."""
    slug = _SLUG_RE.sub("-", name.strip().lower()).strip("-") or "org"
    base = f"org-{slug}"
    if len(base) > 64:
        digest = hashlib.sha256(name.encode("utf-8")).hexdigest()[:8]
        base = f"org-{slug[:40]}-{digest}"[:64]
    if base not in taken:
        return base
    digest = hashlib.sha256(name.encode("utf-8")).hexdigest()[:8]
    return f"{base[:55]}-{digest}"[:64]


def ensure_watchlist_organizations(db: Session) -> int:
    """Insert canonical watchlist organizations that are not already stored.

    Matches existing rows case-insensitively and does not update them, so
    demo risk scores, alert counts, posts, alerts, and narratives stay put.
    Returns the number of rows inserted.
    """
    desired = alias_catalog()
    existing = list(db.scalars(select(Organization)).all())
    existing_names = {row.name.casefold() for row in existing}
    taken_ids = {row.id for row in existing}

    inserted = 0
    for name in sorted(desired, key=str.casefold):
        if name.casefold() in existing_names:
            continue
        org_id = _organization_id(name, taken_ids)
        db.add(
            Organization(
                id=org_id,
                name=name,
                sector=desired[name],
                tickers="[]",
                alert_count=0,
                top_narrative_types="[]",
                risk_score=0.0,
            )
        )
        taken_ids.add(org_id)
        existing_names.add(name.casefold())
        inserted += 1
    return inserted


def ensure_default_watchlist() -> int:
    """Insert missing watchlist rows on the process database and commit.

    Safe to call from API startup. Never deletes posts, alerts, or narratives,
    and never runs demo seeding.
    """
    from app.db.session import SessionLocal, init_db

    init_db()
    db = SessionLocal()
    try:
        inserted = ensure_watchlist_organizations(db)
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

    if inserted:
        print(f"[watchlist] inserted {inserted} organization(s)")
    return inserted
