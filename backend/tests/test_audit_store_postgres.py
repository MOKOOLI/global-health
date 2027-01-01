"""PostgreSQL-only concurrency checks for durable audit-chain serialization.

Run against a dedicated, empty disposable database:
    TEST_DATABASE_URL=postgresql+psycopg://... python -m pytest -q tests/test_audit_store_postgres.py
The normal SQLite suite intentionally skips this file because SQLite does not
provide the row-locking semantics this test is designed to verify.
"""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import os
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.audit_store import append_event, initialize_chain, read_chain, verify_persisted_chain
from app.config import settings
from app.db import Base, SessionLocal
from app.models import AuditChainHead, AuditLogEvent


_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "")
pytestmark = pytest.mark.skipif(
    not _DATABASE_URL.startswith(("postgresql://", "postgresql+")),
    reason="requires a dedicated PostgreSQL TEST_DATABASE_URL",
)


def test_concurrent_appends_are_serialized_without_lost_events():
    """Independent sessions append concurrently; sequence/head must remain contiguous."""
    engine = create_engine(settings.database_url, pool_pre_ping=True)
    Base.metadata.create_all(engine)
    organization_id = f"ci-audit-{uuid4().hex}"
    worker_count = 8
    start_together = Barrier(worker_count)

    try:
        with Session(engine) as db:
            initialize_chain(db, organization_id)
            db.commit()

        def append_one(index: int) -> str:
            start_together.wait(timeout=15)
            with SessionLocal() as db:
                event = append_event(
                    db,
                    organization_id=organization_id,
                    event_id=f"evt-{index}-{uuid4().hex}",
                    actor_id=f"worker-{index}",
                    action="reports:update",
                    resource_type="report",
                    resource_id="report-concurrent",
                    outcome="success",
                    correlation_id=f"trace-{index}",
                )
                db.commit()
                return event.event_id

        with ThreadPoolExecutor(max_workers=worker_count) as pool:
            event_ids = list(pool.map(append_one, range(worker_count)))

        with Session(engine) as db:
            events = read_chain(db, organization_id)
            sequences = db.scalars(
                select(AuditLogEvent.sequence)
                .where(AuditLogEvent.organization_id == organization_id)
                .order_by(AuditLogEvent.sequence.asc())
            ).all()
            head = db.get(AuditChainHead, organization_id)
            assert len(event_ids) == worker_count
            assert len(events) == worker_count
            assert len({event.event_id for event in events}) == worker_count
            assert sequences == list(range(1, worker_count + 1))
            assert head.last_sequence == worker_count
            assert events[-1].event_hash == head.head_hash
            assert verify_persisted_chain(db, organization_id)
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()
