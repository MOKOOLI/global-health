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
    if outcome not in _ALLOWED_OUTCOMES:
        raise ValueError("invalid outcome")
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
    """Verify ordering, links and hashes. Empty chains are valid only without a head."""
    previous = GENESIS
    last_hash: str | None = None
    for event in events:
        if event.previous_hash != previous:
            return False
        payload = asdict(event)
        supplied = payload.pop("event_hash")
        if not isinstance(supplied, str) or hashlib.sha256(_canonical(payload)).hexdigest() != supplied:
            return False
        previous = supplied
        last_hash = supplied
    if expected_head is not None:
        return last_hash == expected_head
    return True
