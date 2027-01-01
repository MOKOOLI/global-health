"""Transactional SQLAlchemy persistence for organization-scoped audit chains.

Call initialize_chain() in the same transaction that provisions an organization.
append_event() requires a pre-existing chain-head row and locks it before advancing.
The caller owns commit/rollback. Never expose update/delete operations for audit rows.
Database credentials should deny UPDATE/DELETE on audit_log_event to the application
role where the deployment's privilege model permits it.
"""
from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .audit import GENESIS, AuditEvent, _valid_token, build_event, verify_chain
from .models import AuditChainHead, AuditLogEvent


class AuditChainNotInitialized(ValueError):
    """Raised when an organization has not been provisioned for audit logging."""


class AuditChainIntegrityError(RuntimeError):
    """Raised when persisted sequence/head metadata disagrees with its event history."""


def initialize_chain(db: Session, organization_id: str) -> AuditChainHead:
    """Provision an empty chain; caller commits with organization creation."""
    if not _valid_token(organization_id):
        raise ValueError("invalid organization_id")
    existing = db.get(AuditChainHead, organization_id)
    if existing is not None:
        return existing
    head = AuditChainHead(
        organization_id=organization_id,
        last_sequence=0,
        head_hash=GENESIS,
        updated_at=datetime.now(timezone.utc).replace(tzinfo=None),
    )
    # A unique primary key arbitrates concurrent provisioning. Isolate the
    # insert in a savepoint so a losing concurrent transaction remains usable.
    try:
        with db.begin_nested():
            db.add(head)
            db.flush()
        return head
    except IntegrityError:
        existing = db.get(AuditChainHead, organization_id)
        if existing is None:
            raise
        return existing


def _as_event(row: AuditLogEvent) -> AuditEvent:
    return AuditEvent(
        event_id=row.event_id,
        occurred_at=row.occurred_at,
        organization_id=row.organization_id,
        actor_id=row.actor_id,
        action=row.action,
        resource_type=row.resource_type,
        resource_id=row.resource_id,
        outcome=row.outcome,
        correlation_id=row.correlation_id,
        previous_hash=row.previous_hash,
        event_hash=row.event_hash,
    )


def append_event(
    db: Session,
    *,
    organization_id: str,
    event_id: str,
    actor_id: str,
    action: str,
    resource_type: str,
    resource_id: str,
    outcome: str,
    correlation_id: str,
    occurred_at: datetime | None = None,
) -> AuditEvent:
    """Append one event atomically; caller commits only after its business change.

    PostgreSQL row locking serializes writers for an initialized organization.
    Unique constraints remain the final defense against duplicate IDs/sequences.
    """
    head = db.scalar(
        select(AuditChainHead)
        .where(AuditChainHead.organization_id == organization_id)
        .with_for_update()
    )
    if head is None:
        raise AuditChainNotInitialized("audit chain must be initialized before append")
    timestamp = occurred_at or datetime.now(timezone.utc)
    if head.last_sequence:
        last = db.scalar(
            select(AuditLogEvent)
            .where(
                AuditLogEvent.organization_id == organization_id,
                AuditLogEvent.sequence == head.last_sequence,
            )
        )
        if last is None or last.event_hash != head.head_hash:
            raise AuditChainIntegrityError("stored audit head does not match latest event")
        last_time = datetime.fromisoformat(last.occurred_at.replace("Z", "+00:00"))
        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            raise ValueError("occurred_at must be timezone-aware")
        if timestamp.astimezone(timezone.utc) < last_time:
            raise ValueError("occurred_at must not precede the previous audit event")
    event = build_event(
        event_id=event_id,
        occurred_at=timestamp,
        organization_id=organization_id,
        actor_id=actor_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        outcome=outcome,
        correlation_id=correlation_id,
        previous_hash=head.head_hash,
    )
    sequence = head.last_sequence + 1
    db.add(AuditLogEvent(
        event_id=event.event_id,
        organization_id=event.organization_id,
        sequence=sequence,
        occurred_at=event.occurred_at,
        actor_id=event.actor_id,
        action=event.action,
        resource_type=event.resource_type,
        resource_id=event.resource_id,
        outcome=event.outcome,
        correlation_id=event.correlation_id,
        previous_hash=event.previous_hash,
        event_hash=event.event_hash,
    ))
    head.last_sequence = sequence
    head.head_hash = event.event_hash
    head.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.flush()
    return event


def read_chain(db: Session, organization_id: str) -> list[AuditEvent]:
    """Read events in immutable sequence order for one organization only."""
    rows = db.scalars(
        select(AuditLogEvent)
        .where(AuditLogEvent.organization_id == organization_id)
        .order_by(AuditLogEvent.sequence.asc())
    ).all()
    return [_as_event(row) for row in rows]


def verify_persisted_chain(db: Session, organization_id: str) -> bool:
    """Verify hashes, contiguous sequence numbers, and the separately stored head."""
    head = db.get(AuditChainHead, organization_id)
    events_query = select(AuditLogEvent).where(
        AuditLogEvent.organization_id == organization_id
    ).order_by(AuditLogEvent.sequence.asc())
    rows = db.scalars(events_query).all()
    if head is None:
        return False
    if head.last_sequence != len(rows):
        return False
    if any(row.sequence != index for index, row in enumerate(rows, start=1)):
        return False
    events = [_as_event(row) for row in rows]
    expected = head.head_hash if head.last_sequence else GENESIS
    if not rows:
        return head.last_sequence == 0 and head.head_hash == GENESIS
    if not verify_chain(events, expected_head=expected):
        return False
    return rows[-1].event_hash == head.head_hash
