"""Append-only, privacy-minimized source audit and comparison primitives."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
import hashlib
import json
import re
from typing import Iterable


class AuditAction(str, Enum):
    REGISTERED = "registered"
    ASSESSED = "assessed"
    INCLUDED = "included"
    EXCLUDED = "excluded"
    REVIEW_REQUESTED = "review_requested"
    LICENSE_VERIFIED = "license_verified"
    LICENSE_REJECTED = "license_rejected"
    CORRECTED = "corrected"
    WITHDRAWN = "withdrawn"


class Decision(str, Enum):
    INCLUDE = "include"
    EXCLUDE = "exclude"
    REVIEW = "review"


@dataclass(frozen=True, slots=True)
class SourceAuditEvent:
    event_id: str
    source_id: str
    action: AuditAction
    decision: Decision
    reason_codes: tuple[str, ...]
    assessment_digest: str
    occurred_at: str
    actor_ref: str
    previous_digest: str
    event_digest: str


@dataclass(frozen=True, slots=True)
class SourceAssessmentSnapshot:
    source_id: str
    assessment_digest: str
    operational_status: str
    provenance_score: int | None
    freshness_score: int | None
    coverage_score: int | None
    continuity_score: int | None
    license_status: str
    reasons: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class AssessmentChange:
    field: str
    before: str | int | None
    after: str | int | None
    significance: str


_GENESIS = "0" * 64
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_ALLOWED_REASON_CODES = frozenset({
    "source_registered", "assessment_completed", "coverage_below_threshold",
    "synthetic_source", "imputed_observations", "stale_source",
    "provenance_incomplete", "long_observation_gap", "license_unverified",
    "license_restricted", "license_verified_by_reviewer", "data_correction",
    "source_withdrawn", "manual_quality_review", "other_documented_reason",
})


def _timestamp(value: str) -> datetime:
    if not isinstance(value, str) or len(value) > 40:
        raise ValueError("occurred_at must be a timezone-aware ISO-8601 timestamp")
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("occurred_at must be a timezone-aware ISO-8601 timestamp") from exc
    if result.tzinfo is None or result.utcoffset() is None:
        raise ValueError("occurred_at must include a timezone")
    return result


def _digest(payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _validate_snapshot(snapshot: SourceAssessmentSnapshot) -> None:
    if not isinstance(snapshot, SourceAssessmentSnapshot):
        raise ValueError("snapshot must be SourceAssessmentSnapshot")
    if not isinstance(snapshot.source_id, str) or not _ID.fullmatch(snapshot.source_id):
        raise ValueError("invalid source_id")
    if not isinstance(snapshot.assessment_digest, str) or not _SHA256.fullmatch(snapshot.assessment_digest):
        raise ValueError("assessment_digest must be a lowercase SHA-256 digest")
    if snapshot.operational_status not in {"ready", "review", "excluded"}:
        raise ValueError("invalid operational_status")
    if snapshot.license_status not in {"verified", "unverified", "restricted", "unknown"}:
        raise ValueError("invalid license_status")
    for field in ("provenance_score", "freshness_score", "coverage_score", "continuity_score"):
        value = getattr(snapshot, field)
        if value is not None and (not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= 100):
            raise ValueError(f"{field} must be an integer from 0 to 100 or None")
    if not isinstance(snapshot.reasons, tuple) or any(
        not isinstance(code, str) or code not in _ALLOWED_REASON_CODES for code in snapshot.reasons
    ):
        raise ValueError("reasons must be a tuple of approved reason codes")


def _event_payload(
    event_id: str, source_id: str, action: AuditAction, decision: Decision,
    reason_codes: tuple[str, ...], assessment_digest: str, occurred_at: str,
    actor_ref: str, previous_digest: str,
) -> dict:
    return {
        "event_id": event_id, "source_id": source_id, "action": action.value,
        "decision": decision.value, "reason_codes": list(reason_codes),
        "assessment_digest": assessment_digest, "occurred_at": occurred_at,
        "actor_ref": actor_ref, "previous_digest": previous_digest,
    }


def append_source_event(
    events: Iterable[SourceAuditEvent],
    *,
    event_id: str,
    source_id: str,
    action: AuditAction,
    decision: Decision,
    reason_codes: tuple[str, ...],
    assessment_digest: str,
    occurred_at: str,
    actor_ref: str,
) -> tuple[SourceAuditEvent, ...]:
    """Append one event after validating the entire existing chain."""
    existing = verify_source_audit_chain(events)
    if existing and source_id != existing[0].source_id:
        raise ValueError("mixed source audit chains are not allowed")
    if not isinstance(event_id, str) or not _ID.fullmatch(event_id):
        raise ValueError("invalid event_id")
    if not isinstance(source_id, str) or not _ID.fullmatch(source_id):
        raise ValueError("invalid source_id")
    if not isinstance(action, AuditAction) or not isinstance(decision, Decision):
        raise ValueError("action and decision must be approved enum values")
    if not isinstance(actor_ref, str) or not _ID.fullmatch(actor_ref):
        raise ValueError("actor_ref must be a non-identifying approved reference")
    if not isinstance(reason_codes, tuple) or not reason_codes or any(
        not isinstance(code, str) or code not in _ALLOWED_REASON_CODES for code in reason_codes
    ):
        raise ValueError("at least one approved reason code is required")
    if len(set(reason_codes)) != len(reason_codes):
        raise ValueError("duplicate reason codes are not allowed")
    if not isinstance(assessment_digest, str) or not _SHA256.fullmatch(assessment_digest):
        raise ValueError("assessment_digest must be a lowercase SHA-256 digest")
    parsed_time = _timestamp(occurred_at)
    if existing and parsed_time <= _timestamp(existing[-1].occurred_at):
        raise ValueError("event timestamps must be strictly increasing")
    if any(item.event_id == event_id for item in existing):
        raise ValueError("duplicate event_id")
    previous = existing[-1].event_digest if existing else _GENESIS
    payload = _event_payload(
        event_id, source_id, action, decision, reason_codes,
        assessment_digest, occurred_at, actor_ref, previous,
    )
    event = SourceAuditEvent(
        event_id=event_id, source_id=source_id, action=action, decision=decision,
        reason_codes=reason_codes, assessment_digest=assessment_digest,
        occurred_at=occurred_at, actor_ref=actor_ref,
        previous_digest=previous, event_digest=_digest(payload),
    )
    return (*existing, event)


def verify_source_audit_chain(events: Iterable[SourceAuditEvent]) -> tuple[SourceAuditEvent, ...]:
    """Verify sequence, uniqueness, source binding, timestamps and every hash link."""
    try:
        chain = tuple(events)
    except TypeError as exc:
        raise ValueError("events must be iterable") from exc
    if not chain:
        return ()
    previous = _GENESIS
    seen_ids: set[str] = set()
    last_time: datetime | None = None
    source_id: str | None = None
    for event in chain:
        if not isinstance(event, SourceAuditEvent):
            raise ValueError("invalid event type")
        if not _ID.fullmatch(event.event_id) or not _ID.fullmatch(event.source_id):
            raise ValueError("invalid event identity")
        if source_id is None:
            source_id = event.source_id
        if event.source_id != source_id:
            raise ValueError("mixed source audit chains are not allowed")
        if event.event_id in seen_ids:
            raise ValueError("duplicate event_id")
        seen_ids.add(event.event_id)
        if not isinstance(event.action, AuditAction) or not isinstance(event.decision, Decision):
            raise ValueError("invalid event action or decision")
        if not isinstance(event.actor_ref, str) or not _ID.fullmatch(event.actor_ref):
            raise ValueError("invalid actor_ref")
        if not isinstance(event.reason_codes, tuple) or not event.reason_codes or any(
            code not in _ALLOWED_REASON_CODES for code in event.reason_codes
        ):
            raise ValueError("invalid reason codes")
        if len(set(event.reason_codes)) != len(event.reason_codes):
            raise ValueError("duplicate reason codes")
        if not _SHA256.fullmatch(event.assessment_digest):
            raise ValueError("invalid assessment digest")
        current_time = _timestamp(event.occurred_at)
        if last_time is not None and current_time <= last_time:
            raise ValueError("event timestamps must be strictly increasing")
        last_time = current_time
        if event.previous_digest != previous:
            raise ValueError("broken previous digest link")
        payload = _event_payload(
            event.event_id, event.source_id, event.action, event.decision,
            event.reason_codes, event.assessment_digest, event.occurred_at,
            event.actor_ref, event.previous_digest,
        )
        expected = _digest(payload)
        if event.event_digest != expected:
            raise ValueError("event digest mismatch")
        previous = expected
    return chain


def compare_source_assessments(
    before: SourceAssessmentSnapshot, after: SourceAssessmentSnapshot
) -> tuple[AssessmentChange, ...]:
    """Compare snapshots for the same source without inventing an overall score."""
    _validate_snapshot(before)
    _validate_snapshot(after)
    if before.source_id != after.source_id:
        raise ValueError("cannot compare different sources")
    fields = (
        ("operational_status", before.operational_status, after.operational_status, "decision"),
        ("provenance_score", before.provenance_score, after.provenance_score, "metadata"),
        ("freshness_score", before.freshness_score, after.freshness_score, "metadata"),
        ("coverage_score", before.coverage_score, after.coverage_score, "surveillance"),
        ("continuity_score", before.continuity_score, after.continuity_score, "surveillance"),
        ("license_status", before.license_status, after.license_status, "publication_gate"),
        ("reasons", ",".join(sorted(before.reasons)), ",".join(sorted(after.reasons)), "explanation"),
        ("assessment_digest", before.assessment_digest, after.assessment_digest, "integrity"),
    )
    return tuple(
        AssessmentChange(field, old, new, significance)
        for field, old, new, significance in fields if old != new
    )


def audit_chain_head(events: Iterable[SourceAuditEvent]) -> str:
    """Return verified chain head; empty chain returns the genesis digest."""
    chain = verify_source_audit_chain(events)
    return chain[-1].event_digest if chain else _GENESIS
