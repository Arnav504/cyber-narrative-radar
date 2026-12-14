"""Watchlist rows must exist after startup/ingest without resetting stored data."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.collectors.rss import RssEntry
from app.core.config import settings
from app.db.base import Base
from app.db.models import Alert, Organization, Post
from app.db.session import get_db
from app.main import app
from app.services.watchlist import ensure_watchlist_organizations
from app.tasks.ingest_rss import ingest_rss, upsert_rss_entry


def _engine(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'watchlist.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    return engine


def test_upsert_rss_entry_stores_plain_text_and_still_classifies(tmp_path) -> None:
    engine = _engine(tmp_path)
    Session = sessionmaker(bind=engine)
    db = Session()
    entry = RssEntry(
        source_name="Example Feed",
        external_id="html-1",
        title="<div>Microsoft ransomware advisory</div>",
        content=(
            "<p>LockBit&nbsp;ransomware and a payment&nbsp;demand</p>"
            "<ul><li>encryption attack</li></ul>"
        ),
        url="https://example.com/rss/html",
        published_at=datetime(2026, 12, 1, tzinfo=timezone.utc),
    )
    assert upsert_rss_entry(db, entry, []) == "inserted"
    db.commit()
    post = db.scalar(select(Post))
    assert post is not None
    assert "<" not in (post.title or "")
    assert "<" not in (post.content or "")
    assert "nbsp" not in (post.content or "").lower()
    assert "ransomware" in (post.content or "").lower()
    assert post.narrative_type == "Ransomware"
    assert "Microsoft" in json.loads(post.organization_mentions)
    db.close()


def test_ingest_on_empty_db_serves_organizations(tmp_path, monkeypatch) -> None:
    engine = _engine(tmp_path)
    Session = sessionmaker(bind=engine)
    db = Session()
    db.add(
        Organization(
            id="org-crowdstrike",
            name="CrowdStrike",
            sector="Technology",
            tickers="[]",
            alert_count=4,
            top_narrative_types="[]",
            risk_score=0.42,
        )
    )
    db.add(
        Post(
            id="post-keep",
            source="rss",
            title="Microsoft ransomware note that must survive",
            content="<p>Existing post must not be deleted</p>",
            organization_mentions=json.dumps(["Microsoft"]),
            narrative_type="Ransomware",
            severity_score=0.8,
        )
    )
    db.add(
        Alert(
            id="alert-keep",
            title="Microsoft ransomware chatter",
            narrative_type="Ransomware",
            organization_name="Microsoft",
            sector="Technology",
            summary="Existing alert must survive watchlist ensure",
        )
    )
    db.commit()
    db.close()

    monkeypatch.setattr("app.tasks.ingest_rss.SessionLocal", Session)
    monkeypatch.setattr("app.tasks.ingest_rss.init_db", lambda: None)
    monkeypatch.setattr(settings, "live_ingest_enabled", False)

    stats = ingest_rss(
        sources=(),
        include_cisa_kev=False,
        include_nvd=False,
        include_reddit=False,
    )
    assert stats["inserted"] == 0
    assert stats["feeds"] == 0

    check = Session()
    kept_post = check.get(Post, "post-keep")
    kept_alert = check.get(Alert, "alert-keep")
    assert kept_post is not None
    assert kept_post.title == "Microsoft ransomware note that must survive"
    assert "<p>" in (kept_post.content or "")
    assert kept_alert is not None
    assert kept_alert.summary == "Existing alert must survive watchlist ensure"
    crowdstrike = check.scalar(
        select(Organization).where(Organization.name == "CrowdStrike")
    )
    assert crowdstrike is not None
    assert crowdstrike.id == "org-crowdstrike"
    assert crowdstrike.risk_score == 0.42
    assert crowdstrike.alert_count == 4
    assert ensure_watchlist_organizations(check) == 0
    check.close()

    def override_get_db():
        session = Session()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            listing = client.get("/api/organizations")
            assert listing.status_code == 200
            body = listing.json()
            assert body
            names = {org["name"] for org in body}
            assert "Microsoft" in names
            assert "Google" in names
            assert "CISA" in names
            assert "CrowdStrike" in names

            detail = client.get("/api/organizations/microsoft")
            assert detail.status_code == 200
            payload = detail.json()
            assert payload["organization"]["name"] == "Microsoft"
            assert payload["organization"]["sector"] == "Technology"
            assert payload["organization"]["slug"] == "microsoft"
            related_titles = [post["title"] for post in payload["related_posts"]]
            assert "Microsoft ransomware note that must survive" in related_titles

            brief = client.get("/api/organizations/microsoft/risk-brief")
            assert brief.status_code == 200
            brief_body = brief.json()
            assert brief_body["organization_name"] == "Microsoft"
            assert brief_body["organization_slug"] == "microsoft"
            assert brief_body["sector"] == "Technology"
            assert brief_body["risk_level"]
    finally:
        app.dependency_overrides.clear()
