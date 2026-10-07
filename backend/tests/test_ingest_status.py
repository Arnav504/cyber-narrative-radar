"""Tests for ingest status tracker and settings flags."""

from datetime import datetime, timezone

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.base import Base
from app.db.models import Post
from app.services.ingest_status import IngestStatusTracker
from app.services.post_freshness import format_utc_timestamp, newest_post_published_at


def test_live_ingest_env_flag_parsing() -> None:
    assert Settings(live_ingest_enabled="1").live_ingest_enabled is True
    assert Settings(live_ingest_enabled="true").live_ingest_enabled is True
    assert Settings(live_ingest_enabled="0").live_ingest_enabled is False
    assert Settings(live_ingest_enabled=False).live_ingest_enabled is False


def test_ingest_status_tracker_lifecycle() -> None:
    tracker = IngestStatusTracker()
    tracker.configure(enabled=True, interval_seconds=120)
    tracker.begin_run()
    snap = tracker.snapshot()
    assert snap["enabled"] is True
    assert snap["running"] is True
    assert snap["last_started_at"] is not None

    tracker.finish_run(
        ok=True,
        stats={"inserted": 2},
        score_stats={"posts_scored": 5, "alerts_upserted": 1},
        next_run_at=datetime(2026, 7, 23, 13, 0, tzinfo=timezone.utc),
    )
    snap = tracker.snapshot()
    assert snap["running"] is False
    assert snap["runs_completed"] == 1
    assert snap["last_stats"]["inserted"] == 2
    assert snap["last_score_stats"]["alerts_upserted"] == 1
    assert snap["last_error"] is None
    assert snap["next_run_at"] == "2026-07-23T13:00:00Z"


def _session() -> Session:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def test_newest_post_published_at_uses_latest_post() -> None:
    db = _session()
    older = datetime(2026, 7, 1, 12, 0, tzinfo=timezone.utc)
    newer = datetime(2026, 10, 7, 15, 4, tzinfo=timezone.utc)
    db.add(
        Post(
            id="post-old",
            source="rss",
            title="Older advisory",
            published_at=older,
        )
    )
    db.add(
        Post(
            id="post-new",
            source="rss",
            title="Newer advisory",
            published_at=newer,
        )
    )
    db.commit()

    assert format_utc_timestamp(newest_post_published_at(db)) == "2026-10-07T15:04:00Z"


def test_newest_post_published_at_empty_database() -> None:
    db = _session()
    assert newest_post_published_at(db) is None
    assert format_utc_timestamp(None) is None


def test_ingest_status_records_errors() -> None:
    tracker = IngestStatusTracker()
    tracker.begin_run()
    tracker.finish_run(ok=False, error="feed timeout")
    snap = tracker.snapshot()
    assert snap["last_error"] == "feed timeout"
    assert snap["last_success_at"] is None
