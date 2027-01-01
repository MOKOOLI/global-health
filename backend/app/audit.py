"""Privacy-minimizing, hash-chained audit event primitives.

This is a domain primitive, not a durable audit store. Persist events append-only,
restrict write access, and periodically anchor chain heads outside the database
before treating the chain as tamper-evident operational evidence.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
import json
import re
from typing import Iterable

GENESIS = "0" * 64
_TOKEN = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,127}$")
_ALLOWED_OUTCOMES = frozenset({"success", "denied", "failure"})


@dataclass(frozen=True, slots=True)
class AuditEvent:
    event_id: str
    occurred_at: str
    organization_id: str
    actor_id: str
    action: str
    resource_type: str
    resource_id: str
    outcome: str
    correlation_id: str
    previous_hash: str
    event_hash: str


def _valid_token(value: str) -> bool:
    return isinstance(value, str) and bool(_TOKEN.fullmatch(value))


def _canonical(event: dict[str, str]) -> bytes:
    return json.dumps(event, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def build_event(
    *,
    event_id: str,
    occurred_at: datetime,
    organization_id: str,
    actor_id: str,
    action: str,
    resource_type: str,
    resource_id: str,
    outcome: str,
    correlation_id: str,
    previous_hash: str = GENESIS,
) -> AuditEvent:
    """Build a privacy-minimized event; arbitrary payloads are intentionally unsupported."""
    for name, value in {
        "event_id": event_id, "organization_id": organization_id, "actor_id": actor_id,
        "action": action, "resource_type": resource_type, "resource_id": resource_id,
        "correlation_id": correlation_id,
    }.items():
        if not _valid_token(value):
            raise ValueError(f"invalid {name}")
    if not isinstance(outcome, str) or outcome not in _ALLOWED_OUTCOMES:
        raise ValueError("invalid outcome")
    if not isinstance(occurred_at, datetime):
        raise ValueError("occurred_at must be a datetime")
    if occurred_at.tzinfo is None or occurred_at.utcoffset() is None:
        raise ValueError("occurred_at must be timezone-aware")
    if not isinstance(previous_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", previous_hash):
        raise ValueError("invalid previous_hash")
    payload = {
        "event_id": event_id,
        "occurred_at": occurred_at.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
        "organization_id": organization_id,
        "actor_id": actor_id,
        "action": action,
        "resource_type": resource_type,
        "resource_id": resource_id,
        "outcome": outcome,
        "correlation_id": correlation_id,
        "previous_hash": previous_hash,
    }
    digest = hashlib.sha256(_canonical(payload)).hexdigest()
    return AuditEvent(**payload, event_hash=digest)


def verify_chain(events: Iterable[AuditEvent], *, expected_head: str | None = None) -> bool:
    """Verify one organization's chain, including links, identity, time and hashes.

    An empty chain is valid only when no expected head is supplied. The verifier
    deliberately fails closed for malformed records and iterables.
    """
    if expected_head is not None and (
        not isinstance(expected_head, str)
        or not re.fullmatch(r"[0-9a-f]{64}", expected_head)
    ):
        return False
    previous = GENESIS
    last_hash: str | None = None
    seen_ids: set[str] = set()
    organization_id: str | None = None
    previous_time: datetime | None = None
    try:
        for event in events:
            if not isinstance(event, AuditEvent):
                return False
            fields = {
                "event_id": event.event_id,
                "organization_id": event.organization_id,
                "actor_id": event.actor_id,
                "action": event.action,
                "resource_type": event.resource_type,
                "resource_id": event.resource_id,
                "correlation_id": event.correlation_id,
            }
            if any(not _valid_token(value) for value in fields.values()):
                return False
            if event.event_id in seen_ids:
                return False
            seen_ids.add(event.event_id)
            if organization_id is None:
                organization_id = event.organization_id
            elif event.organization_id != organization_id:
                return False
            if event.outcome not in _ALLOWED_OUTCOMES:
                return False
            if event.previous_hash != previous:
                return False
            if not isinstance(event.occurred_at, str) or len(event.occurred_at) > 40:
                return False
            occurred_at = datetime.fromisoformat(event.occurred_at.replace("Z", "+00:00"))
            if occurred_at.tzinfo is None or occurred_at.utcoffset() is None:
                return False
            if previous_time is not None and occurred_at < previous_time:
                return False
            supplied = event.event_hash
            if not isinstance(supplied, str) or not re.fullmatch(r"[0-9a-f]{64}", supplied):
                return False
            payload = asdict(event)
            payload.pop("event_hash")
            if hashlib.sha256(_canonical(payload)).hexdigest() != supplied:
                return False
            previous = last_hash = supplied
            previous_time = occurred_at
    except (AttributeError, TypeError, ValueError, OverflowError):
        return False
    if expected_head is not None:
        return last_hash == expected_head
    return True
