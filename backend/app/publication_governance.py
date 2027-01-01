"""Immutable publication corrections, notification intents and export manifests.

Pure domain contracts only. Callers must persist events atomically, authorize actors,
deliver notifications idempotently, and stream export bytes from a trusted renderer.
No patient-level content or recipient addresses are stored here.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
import hashlib
import json
import re


_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_TOKEN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$")
_GENESIS = "0" * 64
_REASON_CODES = frozenset({
    "source_correction", "methodology_correction", "data_quality_issue",
    "license_change", "superseded_analysis", "withdrawal_request",
    "publication_error", "other_documented",
})


class PublicationChange(str, Enum):
    CORRECTED = "corrected"
    SUPERSEDED = "superseded"
    RETRACTED = "retracted"


class ExportAudience(str, Enum):
    INTERNAL = "internal"
    PUBLIC = "public"


@dataclass(frozen=True, slots=True)
class PublicationChangeEvent:
    event_id: str
    organization_id: str
    artifact_id: str
    publication_id: str
    version_number: int
    change: PublicationChange
    reason_code: str
    explanation: str
    actor_id: str
    occurred_at: str
    replacement_publication_id: str | None
    previous_event_hash: str
    event_hash: str


@dataclass(frozen=True, slots=True)
class NotificationIntent:
    intent_id: str
    organization_id: str
    publication_id: str
    change_event_hash: str
    audience: str
    locale: str
    idempotency_key: str
    created_at: str


@dataclass(frozen=True, slots=True)
class ExportManifest:
    export_id: str
    organization_id: str
    artifact_id: str
    version_number: int
    publication_id: str
    publication_manifest_sha256: str
    dataset_snapshot_sha256: str
    analysis_provenance_sha256: str
    format: str
    audience: ExportAudience
    content_sha256: str
    content_size_bytes: int
    created_at: str
    expires_at: str | None


def _token(value: str, field: str) -> None:
    if not isinstance(value, str) or not _TOKEN.fullmatch(value):
        raise ValueError(f"invalid {field}")


def _digest(value: str, field: str) -> None:
    if not isinstance(value, str) or not _SHA256.fullmatch(value):
        raise ValueError(f"{field} must be lowercase SHA-256")


def _time(value: str, field: str) -> datetime:
    if not isinstance(value, str) or not value.strip() or len(value) > 40:
        raise ValueError(f"invalid {field}")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field} must be ISO-8601") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{field} must include timezone")
    return parsed


def _canonical(payload: dict[str, object]) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _event_payload(event: PublicationChangeEvent) -> dict[str, object]:
    return {
        "event_id": event.event_id,
        "organization_id": event.organization_id,
        "artifact_id": event.artifact_id,
        "publication_id": event.publication_id,
        "version_number": event.version_number,
        "change": event.change.value,
        "reason_code": event.reason_code,
        "explanation": event.explanation,
        "actor_id": event.actor_id,
        "occurred_at": event.occurred_at,
        "replacement_publication_id": event.replacement_publication_id,
        "previous_event_hash": event.previous_event_hash,
    }


def build_publication_change(
    *, event_id: str, organization_id: str, artifact_id: str,
    publication_id: str, version_number: int, change: PublicationChange,
    reason_code: str, explanation: str, actor_id: str, occurred_at: str,
    previous_event_hash: str = _GENESIS,
    replacement_publication_id: str | None = None,
) -> PublicationChangeEvent:
    for value, field in (
        (event_id, "event_id"), (organization_id, "organization_id"),
        (artifact_id, "artifact_id"), (publication_id, "publication_id"),
        (actor_id, "actor_id"),
    ):
        _token(value, field)
    if not isinstance(version_number, int) or isinstance(version_number, bool) or version_number < 1:
        raise ValueError("version_number must be positive")
    if not isinstance(change, PublicationChange):
        raise ValueError("invalid publication change")
    if reason_code not in _REASON_CODES:
        raise ValueError("invalid reason code")
    if not isinstance(explanation, str) or not explanation.strip() or len(explanation) > 2000:
        raise ValueError("a concise documented explanation is required")
    _time(occurred_at, "occurred_at")
    _digest(previous_event_hash, "previous_event_hash")
    if change == PublicationChange.SUPERSEDED:
        _token(replacement_publication_id or "", "replacement_publication_id")
        if replacement_publication_id == publication_id:
            raise ValueError("replacement publication must be distinct")
    elif replacement_publication_id is not None:
        raise ValueError("replacement publication is only valid for superseding")
    event = PublicationChangeEvent(
        event_id=event_id, organization_id=organization_id, artifact_id=artifact_id,
        publication_id=publication_id, version_number=version_number, change=change,
        reason_code=reason_code, explanation=explanation.strip(), actor_id=actor_id,
        occurred_at=_time(occurred_at, "occurred_at").isoformat().replace("+00:00", "Z"),
        replacement_publication_id=replacement_publication_id,
        previous_event_hash=previous_event_hash, event_hash="0" * 64,
    )
    return PublicationChangeEvent(
        **{**_event_payload(event), "event_hash": hashlib.sha256(_canonical(_event_payload(event))).hexdigest()}
    )


def validate_publication_change_history(events: tuple[PublicationChangeEvent, ...]) -> bool:
    """Validate a single publication's append-only hash chain and legal transitions."""
    previous = _GENESIS
    seen_ids: set[str] = set()
    terminal = False
    last_time: datetime | None = None
    identity: tuple[str, str, str] | None = None
    for event in events:
        current_identity = (event.organization_id, event.artifact_id, event.publication_id)
        if identity is None:
            identity = current_identity
        elif current_identity != identity:
            raise ValueError("change history crosses publication or organization boundary")
        if event.event_id in seen_ids:
            raise ValueError("duplicate change event id")
        seen_ids.add(event.event_id)
        if terminal:
            raise ValueError("no changes are allowed after superseding or retraction")
        if event.previous_event_hash != previous:
            raise ValueError("broken publication change chain")
        if not isinstance(event.change, PublicationChange):
            raise ValueError("invalid publication change")
        _digest(event.event_hash, "event_hash")
        if hashlib.sha256(_canonical(_event_payload(event))).hexdigest() != event.event_hash:
            raise ValueError("publication change event hash mismatch")
        current_time = _time(event.occurred_at, "occurred_at")
        if last_time is not None and current_time < last_time:
            raise ValueError("change timestamps must be non-decreasing")
        if event.change == PublicationChange.SUPERSEDED and not event.replacement_publication_id:
            raise ValueError("superseding requires a replacement publication")
        if event.change != PublicationChange.SUPERSEDED and event.replacement_publication_id is not None:
            raise ValueError("unexpected replacement publication")
        terminal = event.change in {PublicationChange.SUPERSEDED, PublicationChange.RETRACTED}
        previous, last_time = event.event_hash, current_time
    return True


def build_notification_intent(
    *, intent_id: str, organization_id: str, publication_id: str,
    change_event_hash: str, audience: str, locale: str,
    idempotency_key: str, created_at: str,
) -> NotificationIntent:
    for value, field in (
        (intent_id, "intent_id"), (organization_id, "organization_id"),
        (publication_id, "publication_id"), (idempotency_key, "idempotency_key"),
    ):
        _token(value, field)
    _digest(change_event_hash, "change_event_hash")
    if audience not in {"subscribers", "organization_members", "public_followers"}:
        raise ValueError("invalid notification audience")
    if locale not in {"fa", "en"}:
        raise ValueError("locale must be fa or en")
    _time(created_at, "created_at")
    return NotificationIntent(
        intent_id, organization_id, publication_id, change_event_hash,
        audience, locale, idempotency_key,
        _time(created_at, "created_at").isoformat().replace("+00:00", "Z"),
    )


def validate_notification_intents(intents: tuple[NotificationIntent, ...]) -> bool:
    """Reject duplicate idempotency keys within the supplied dispatch batch."""
    keys: set[tuple[str, str]] = set()
    ids: set[str] = set()
    for intent in intents:
        key = (intent.organization_id, intent.idempotency_key)
        if key in keys or intent.intent_id in ids:
            raise ValueError("duplicate notification intent or idempotency key")
        keys.add(key)
        ids.add(intent.intent_id)
        _digest(intent.change_event_hash, "change_event_hash")
        if intent.locale not in {"fa", "en"}:
            raise ValueError("invalid notification locale")
    return True


def build_export_manifest(
    *, export_id: str, organization_id: str, artifact_id: str,
    version_number: int, publication_id: str, publication_manifest_sha256: str,
    dataset_snapshot_sha256: str, analysis_provenance_sha256: str,
    format: str, audience: ExportAudience, content_sha256: str,
    content_size_bytes: int, created_at: str, expires_at: str | None = None,
    source_license_statuses: tuple[str, ...],
) -> ExportManifest:
    for value, field in (
        (export_id, "export_id"), (organization_id, "organization_id"),
        (artifact_id, "artifact_id"), (publication_id, "publication_id"),
    ):
        _token(value, field)
    if not isinstance(version_number, int) or isinstance(version_number, bool) or version_number < 1:
        raise ValueError("version_number must be positive")
    for value, field in (
        (publication_manifest_sha256, "publication_manifest_sha256"),
        (dataset_snapshot_sha256, "dataset_snapshot_sha256"),
        (analysis_provenance_sha256, "analysis_provenance_sha256"),
        (content_sha256, "content_sha256"),
    ):
        _digest(value, field)
    if format not in {"json", "csv", "pdf"}:
        raise ValueError("unsupported export format")
    if not isinstance(audience, ExportAudience):
        raise ValueError("invalid export audience")
    if not isinstance(content_size_bytes, int) or isinstance(content_size_bytes, bool) or not 0 < content_size_bytes <= 100_000_000:
        raise ValueError("content_size_bytes must be between 1 and 100 MB")
    created = _time(created_at, "created_at")
    expires = _time(expires_at, "expires_at") if expires_at else None
    if expires is not None and expires <= created:
        raise ValueError("export expiry must follow creation")
    if not source_license_statuses or any(s not in {"verified", "unverified", "restricted", "unknown"} for s in source_license_statuses):
        raise ValueError("source license statuses are required and must be valid")
    if audience == ExportAudience.PUBLIC and any(s != "verified" for s in source_license_statuses):
        raise ValueError("public export blocked until every source license is verified")
    return ExportManifest(
        export_id, organization_id, artifact_id, version_number, publication_id,
        publication_manifest_sha256, dataset_snapshot_sha256,
        analysis_provenance_sha256, format, audience, content_sha256,
        content_size_bytes, created.isoformat().replace("+00:00", "Z"),
        expires.isoformat().replace("+00:00", "Z") if expires else None,
    )
