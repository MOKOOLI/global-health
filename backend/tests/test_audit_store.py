from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, update
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.audit import GENESIS
from app.audit_store import (
    AuditChainIntegrityError,
    AuditChainNotInitialized,
    append_event,
    initialize_chain,
    read_chain,
    verify_persisted_chain,
)
from app.db import Base
from app.models import AuditChainHead, AuditLogEvent


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        yield session
    Base.metadata.drop_all(engine)
    engine.dispose()


def _append(db, event_id, org="org-a", occurred_at=None):
    return append_event(
        db,
        organization_id=org,
        event_id=event_id,
        actor_id="member-a",
        action="reports:read",
        resource_type="report",
        resource_id="report-1",
        outcome="success",
        correlation_id="trace-1",
        occurred_at=occurred_at or datetime(2027, 1, 1, tzinfo=timezone.utc),
    )


def test_append_requires_preprovisioned_chain(db):
    assert not verify_persisted_chain(db, "org-a")
    with pytest.raises(AuditChainNotInitialized):
        _append(db, "evt-1")
    initialize_chain(db, "org-a")
    assert verify_persisted_chain(db, "org-a")


def test_initialize_chain_is_idempotent_for_an_existing_organization(db):
    first = initialize_chain(db, "org-a")
    second = initialize_chain(db, "org-a")
    assert first.organization_id == second.organization_id == "org-a"
    assert second.last_sequence == 0
    assert verify_persisted_chain(db, "org-a")


def test_persisted_chain_advances_sequence_and_verifies_head(db):
    initialize_chain(db, "org-a")
    first = _append(db, "evt-1")
    second = _append(
        db, "evt-2",
        occurred_at=datetime(2027, 1, 2, tzinfo=timezone.utc),
    )
    db.commit()

    assert first.previous_hash == GENESIS
    assert second.previous_hash == first.event_hash
    assert verify_persisted_chain(db, "org-a")
    assert [event.event_id for event in read_chain(db, "org-a")] == ["evt-1", "evt-2"]
    head = db.get(AuditChainHead, "org-a")
    assert head.last_sequence == 2
    assert head.head_hash == second.event_hash


def test_organizations_have_independent_chains(db):
    initialize_chain(db, "org-a")
    initialize_chain(db, "org-b")
    event_a = _append(db, "evt-a", org="org-a")
    event_b = _append(db, "evt-b", org="org-b")
    db.commit()

    assert event_a.previous_hash == GENESIS
    assert event_b.previous_hash == GENESIS
    assert verify_persisted_chain(db, "org-a")
    assert verify_persisted_chain(db, "org-b")
    assert [e.event_id for e in read_chain(db, "org-a")] == ["evt-a"]


def test_failed_business_transaction_rolls_back_event_and_head(db):
    # Provisioning is a committed lifecycle transaction; the business operation
    # then shares one transaction with its audit append.
    initialize_chain(db, "org-a")
    db.commit()
    _append(db, "evt-rolled-back")
    db.rollback()

    assert db.get(AuditChainHead, "org-a").last_sequence == 0
    assert read_chain(db, "org-a") == []
    assert verify_persisted_chain(db, "org-a")


def test_duplicate_event_id_is_rejected_by_database_constraint(db):
    initialize_chain(db, "org-a")
    _append(db, "evt-1")
    db.commit()

    with pytest.raises(Exception):
        _append(db, "evt-1", occurred_at=datetime(2027, 1, 2, tzinfo=timezone.utc))
        db.commit()
    db.rollback()


def test_persisted_chain_detects_head_or_event_tampering(db):
    initialize_chain(db, "org-a")
    _append(db, "evt-1")
    db.commit()
    db.execute(
        update(AuditLogEvent)
        .where(AuditLogEvent.event_id == "evt-1")
        .values(resource_id="forged")
    )
    db.commit()

    assert not verify_persisted_chain(db, "org-a")


def test_append_rejects_non_monotonic_timestamps(db):
    initialize_chain(db, "org-a")
    _append(db, "evt-1")
    db.commit()
    with pytest.raises(ValueError, match="precede"):
        _append(
            db,
            "evt-2",
            occurred_at=datetime(2026, 12, 31, tzinfo=timezone.utc),
        )
